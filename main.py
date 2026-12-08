from fastapi import FastAPI

app = FastAPI(
    title="PaySplit API",
    description="Backend API for automated salary splitting",
    version="1.0.0"
)


@app.get("/")
def home():
    return {"message": "Welcome to PaySplit API"}