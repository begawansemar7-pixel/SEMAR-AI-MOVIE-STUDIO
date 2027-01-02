"""Actual FFmpeg media assembly. Input is a bounded, owned, checksummed local file, never a URL."""
from pathlib import Path
import tempfile, subprocess, json, hashlib, math

def run(args,timeout=90):
    try:return subprocess.run(args,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
    except subprocess.TimeoutExpired as e:raise RuntimeError("Media process timed out") from e
    except subprocess.CalledProcessError as e:raise RuntimeError("Media process failed") from e

def probe(cfg,path):
    r=run([cfg.ffprobe,"-v","error","-protocol_whitelist","file,pipe","-show_streams","-show_format","-of","json",str(path)],timeout=15)
    return json.loads(r.stdout)

def validate_input(cfg,path,expected):
    info=probe(cfg,path);streams=info.get("streams",[])
    videos=[s for s in streams if s.get("codec_type")=="video"]
    audio=[s for s in streams if s.get("codec_type")=="audio"]
    fmt=set(info.get("format",{}).get("format_name","").split(","))
    expected_format={"image":{"png_pipe","jpeg_pipe","webp_pipe","image2"},"video":{"mov","mp4"},"audio":{"wav","mp3","mov","mp4","m4a"}}
    if expected not in expected_format or not fmt.intersection(expected_format[expected]):raise ValueError("Unsupported media container")
    if expected in ("image","video"):
        if not videos:raise ValueError("Media has no visual stream")
        s=videos[0]
        if not (1<=int(s.get("width",0))<=4096 and 1<=int(s.get("height",0))<=4096):raise ValueError("Unsupported visual dimensions")
        if expected=="image" and s.get("codec_name") not in ("png","mjpeg","webp"):raise ValueError("Only PNG, JPEG and WebP stills are supported")
        if expected=="video" and s.get("codec_name") not in ("h264","hevc","av1","mpeg4","vp9"):raise ValueError("Unsupported video codec")
    elif expected=="audio":
        if not audio or videos:raise ValueError("Audio-only input required")
        if audio[0].get("codec_name") not in ("aac","mp3","pcm_s16le","pcm_s24le","pcm_f32le"):raise ValueError("Unsupported audio codec")
    if expected!="image":
        dur=float(info.get("format",{}).get("duration","0"))
        if not math.isfinite(dur) or not 0<dur<=180:raise ValueError("Media duration must be 0–180 seconds")
    else:dur=None
    return {"duration":dur,"width":videos[0].get("width") if videos else None,"height":videos[0].get("height") if videos else None}

def render_movie(cfg,plan,assets,audio,storage,progress):
    width,height=(1280,720) if plan["ratio"]=="16:9" else (720,1280)
    fps=24;total=sum(x["duration_seconds"] for x in plan["shots"])
    if total!=plan["duration_seconds"] or not 1<=total<=cfg.max_render_seconds:raise ValueError("Invalid render duration")
    with tempfile.TemporaryDirectory(prefix="semar-render-") as tmp:
        d=Path(tmp);clips=[]
        for i,s in enumerate(plan["shots"]):
            progress("render_shot_"+s["id"])
            a=assets[s["id"]];source=d/("input_"+str(i)+"."+a["object_key"].rsplit(".",1)[-1])
            raw=storage.get(a["object_key"],cfg.max_upload)
            if hashlib.sha256(raw).hexdigest()!=a["sha256"]:raise ValueError("Source asset checksum changed")
            source.write_bytes(raw);validate_input(cfg,source,a["kind"])
            target=d/f"clip_{i:02d}.mp4"
            dur=s["duration_seconds"]
            vf=f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={fps},format=yuv420p"
            if a["kind"]=="video":vf+=f",tpad=stop_mode=clone:stop_duration={dur}"
            input_flags=["-loop","1","-framerate",str(fps)] if a["kind"]=="image" else []
            args=[cfg.ffmpeg,"-hide_banner","-loglevel","error","-nostdin","-y","-threads","2","-protocol_whitelist","file,pipe",*input_flags,"-i",str(source),"-map","0:v:0","-an","-sn","-dn","-vf",vf,"-filter_threads","1","-t",str(dur),"-c:v","libx264","-threads","2","-preset","veryfast","-crf","23","-pix_fmt","yuv420p",str(target)]
            run(args,timeout=120);clips.append(target)
        progress("assembly")
        concat=d/"concat.txt";concat.write_text("".join("file '"+p.name+"'\n" for p in clips))
        silent=d/"silent.mp4"
        run([cfg.ffmpeg,"-hide_banner","-loglevel","error","-nostdin","-y","-protocol_whitelist","file,pipe","-f","concat","-safe","1","-i",str(concat),"-map","0:v:0","-c","copy","-movflags","+faststart",str(silent)],timeout=90)
        output=silent
        if audio:
            progress("audio_mix")
            raw=storage.get(audio["object_key"],cfg.max_upload)
            if hashlib.sha256(raw).hexdigest()!=audio["sha256"]:raise ValueError("Audio checksum changed")
            a_path=d/("authorized_audio."+audio["object_key"].rsplit(".",1)[-1]);a_path.write_bytes(raw)
            validate_input(cfg,a_path,"audio")
            output=d/"final.mp4"
            run([cfg.ffmpeg,"-hide_banner","-loglevel","error","-nostdin","-y","-protocol_whitelist","file,pipe","-i",str(silent),"-protocol_whitelist","file,pipe","-i",str(a_path),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-af","apad","-t",str(total),"-movflags","+faststart",str(output)],timeout=90)
        progress("technical_qa")
        info=probe(cfg,output);v=next(s for s in info["streams"] if s["codec_type"]=="video");dur=float(info["format"]["duration"])
        aud=any(s["codec_type"]=="audio" for s in info["streams"])
        if (v["width"],v["height"])!=(width,height) or abs(dur-total)>0.20 or v["codec_name"]!="h264" or v.get("avg_frame_rate")!="24/1" or aud!=bool(audio):raise RuntimeError("Final MP4 failed technical QA")
        # Decode entire final video; structural probe alone is insufficient.
        run([cfg.ffmpeg,"-v","error","-xerror","-nostdin","-protocol_whitelist","file,pipe","-i",str(output),"-map","0:v:0","-map","0:a:0?","-f","null","-"],timeout=120)
        if output.stat().st_size>cfg.max_output_bytes:raise RuntimeError("Output exceeds render storage limit")
        content=output.read_bytes()
        return content,{"duration_seconds":dur,"width":width,"height":height,"fps":fps,"video_codec":"h264","has_audio":aud,"sha256":hashlib.sha256(content).hexdigest(),"bytes":len(content),"type":"rendered_assembly","verified_decode":True}
