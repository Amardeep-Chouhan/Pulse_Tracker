from fastapi import FastAPI

app = FastAPI(
    title="PulseTrack API",
    description="Open-source website analytics platform",
    version="0.1.0",
)


@app.get("/health")
def health_check():
    return {"status": "ok"}