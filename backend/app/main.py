from fastapi import FastAPI

app = FastAPI(
    title="CourseLens API",
    description="AI-powered course knowledge assistant",
    version="0.1.0",
)


@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "service": "courselens-api",
        "version": "0.1.0",
    }
