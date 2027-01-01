# Video Style Proof and Final Audit

## Verify locked assets before production

- List every locked character, presenter, mascot, or cast asset the host skill names, with its exact master path and variant, before storyboarding, delegating, or rendering. This gate applies to a full production and a combined-skills video as well as a proof.

- Check that each master file actually exists on disk and open it to confirm it is the right variant. A skill describing the character, naming a path, or listing identity markers is not the asset itself.

- Search the workspace and the locations the host skill names when a master is not at its expected path. Check other locations only where the user has authorised access for this work, and report only the places actually checked rather than claiming the asset does not exist.

- Stop before rendering when a locked master is missing, and ask the user to upload it or point to where it lives. Work that does not depend on that asset can continue, but scenes that depend on it wait.

- Never redraw, trace, reinterpret in another style, generate a lookalike, or substitute a generic character for a missing locked asset. Naming the substitute honestly in a defect list does not make the result sendable.

- Put the verified master path and the stop-if-missing rule in every delegated production brief. Treat a report that used a fallback, redrawn, or substitute presenter as a failed gate, and escalate the asset request instead of delivering it as finished.

- Save a master the user supplies to the locked location the host skill expects, verify it opens and matches the intended variant, and reuse it from there in later productions.

## Scope the adaptation before building

- Explain what an outside skill, repo, or reference video does and compare it with the current production method before touching it. Clone or download it read-only only with the user's approval, and do not run its scripts.

- Adapt the visual grammar and technique only. Keep the established characters, cast markers, and production pipeline unchanged unless the user explicitly says otherwise, and leave the source brand names and logos out of the result.

- Name the quality bar the proof will be judged against before building, including any locked rendering standard that already applies to code-rendered video. Load that standard with `muse.read` and treat it as binding on the proof, even when the proof's style or command is new.

## Prove one example at the full standard

- Build one proof first when several styles, locations, or variants are on the table. A still or a few seconds is enough, and the rest wait until the user rates that one. When the user explicitly chooses the full build instead, build it full.

- Keep the proof short without simplifying how it is made. Render it through the real pipeline at the locked bar, with dense textured geometry and objects that resemble the real thing in silhouette, parts, materials, and scale.

- Never send a flat placeholder, plain shapes, or a quick mock-up as the proof when the locked bar is real-looking 3D. Speed does not lower the bar, and a below-bar proof reads as a failed proof rather than a draft.

- Show 3D assets as a 3D world or studio the user can orbit when the request is for the assets themselves. A flat catalogue of pictures can sit beside it, but it does not replace the 3D view.

- Say plainly before sending anything when the proof cannot reach the locked bar yet, and what is missing. Do not let the user discover a known shortfall by rating it.

## Audit the final file before delivery or upload

- Audit the final file itself as a viewer and listener before delivery or upload, including in a batch the user has already authorised. A storyboard pass, a contact sheet, a loudness number, or a mute comprehension pass does not override a defect that is visible or audible in the finished file.

- When the user reports a defect in a finished video, confirm and measure that defect in the final file first, then report what else the audit finds. Do not answer from the earlier gate paperwork or talk the user out of what they saw or heard.

- Extract frames from the final file and look at them at display size. A render log or probe number passing does not pass a frame that looks wrong.

- Check that every named object is recognisable as itself, whole inside the frame with a safe margin, grounded by a contact shadow, and lit by the light the scene claims to have.

- Compare any locked character or presenter in the storyboard and final frames against the verified master, and compare each recurring character across shots. Face, skin tone, outfit, and identity markers must match the master itself rather than a description of it, and one shot drifting from the rest is a failed gate even when every other shot matches.

- Check that narration and picture agree on each beat. The location, time, weather, event, supporting characters, and evidence props the narration names must be visible on screen, not only mentioned.

- Check that locations genuinely change across a series or batch instead of repeating one set with new poses. Vary the place, time, and weather, and build new sets rather than recolouring the old one.

- Measure the background of a narrated video as music and ambience combined, not as separate tracks that each look quiet. Keep that combined background about 8 to 12 dB under the voice with ducking while narration plays, and check the final file for quiet gaps between sentences and for real dynamics, using a loudness range above 4 LU as the working check for a narrated short. A file that meets its integrated loudness target only because the background is loud has failed.

- Zoom in on the payoff beat in the final frames. Physical contact the narration claims, such as hands held or an object handed over, must visibly touch, and the payoff expression must match the emotion instead of repeating the neutral face from ordinary shots.

- Keep evidence props at a realistic scale in the scene. Make writing readable with an insert close-up or a camera move toward the prop, never by enlarging a card, note, or label into a sign that covers the set or the characters.

- Give the closing cliff object hero size in its frame and turn the characters toward it with a clear eye line. A small door, object, or figure in a corner that only the narration makes mysterious has failed.

- Choose the camera from the narration clause. A change of clause needs at least a change of shot, a change of place or time needs a change of scene, and the viewer must never see the same frame for two clauses in a row. Use a side three-quarter shot for an action, an insert close-up for evidence, a close-up or over-shoulder shot for a reaction, the watching character's point of view for spying or looking, and a hero framing of the threat or cliff object with the characters smaller and turned toward it.

- Revise internally when any check fails, re-rendering the failing beat where needed. Do not upload, deliver, or report a result as passed while a check above fails, and do not record a known compromise as a pass. Send the result only when it passes the same checks the user would apply.

## FRAMEWORK PICKER (wajib di intake, terkunci kreator 2026-12-27)

Di skill ini picker overlay `framework_picker` (/framework) berperan
sebagai QC saja, bukan intake: audit final memeriksa deklarasi
`FRAMEWORK:` ada di intake/storyboard produksi yang diaudit, beat di
scene table cocok dengan adegan final, hook lolos mute test 0–3 detik,
dan payoff terlihat serta menjawab hook (thumbnail tanpa spoiler
payoff, satu kesimpulan/CTA). Deklarasi hilang atau payoff tidak
menjawab hook = temuan audit yang harus diperbaiki sebelum delivery,
bukan catatan kaki.

## Hold the rating gate

- When sending a result for the user's rating, send the video as a download link rather than relying on an in-chat player, and state that it is not posted. For a proof, state that the style is not locked as a skill or rule yet, and ask for the user's rating in one short message.

- Own the defects plainly when the user rejects a proof or full build, without defending it. Revise that same result against the named defects and bring it back for a new rating.

- Treat approval of one proof as the standard for the rest. Raise the remaining styles or variants to that approved example before sending them, instead of sending each at its own lower bar.

- Lock a new style as a skill or standing rule, batch that style, or post a result sent for rating only after the user rates it and says it is OK. Silence is neither approval nor rejection, so do not apply an unanswered proposal to a running slate.

## Available connectors

- Use `muse.connector_search` to find other connectors and `muse.skill_search` to find related skills.

- If nothing here fits, look on the web for a maintained API or MCP server and set it up with [Custom Connectors and MCPs](/opt/muse/skills/custom-connector-setup/SKILL.md), or build a custom connector.

## Alternatives for better results

- Prove the hardest style or object first when the user lets you choose. If the hardest one passes the bar, the easier ones inherit a proven pipeline instead of separate guesses.

- Keep the approved proof file and its frames with the project. Later revisions can then be compared against the exact example the user approved.
