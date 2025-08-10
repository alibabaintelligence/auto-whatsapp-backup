from fastapi import FastAPI


app = FastAPI(title="Call to Message API", version="0.1.0")


@app.get("/")
def read_root() -> dict:
    return {"message": "API is running", "version": app.version}


@app.get("/health")
def healthcheck() -> dict:
    return {"status": "ok"}


