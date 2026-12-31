from fastapi import FastAPI

app = FastAPI(title='SEMAR Movie Studio API', version='0.1.0')

@app.get('/health')
def health():
    return {'status': 'ok', 'mode': 'development'}
