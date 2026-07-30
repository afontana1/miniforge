from miniforge import App, Depends, JSONResponse, Request, SignedCookieSession, require_basic_auth, verify_password

app = App(title="MiniForge Final")
sessions = SignedCookieSession("dev-secret-change-me")


def current_user(request: Request):
    credentials = require_basic_auth(request)
    if credentials.username != "admin" or not verify_password(credentials.password, "secret"):
        from miniforge import HTTPException
        raise HTTPException(401, "Bad credentials", headers={"WWW-Authenticate": "Basic"})
    return credentials.username


@app.get("/private")
async def private_area(user: str = Depends(current_user)):
    return {"user": user, "ok": True}


@app.get("/session")
async def read_session(request: Request):
    data = sessions.load(request)
    data["visits"] = data.get("visits", 0) + 1
    return JSONResponse({"session": data}, headers=sessions.save_headers(data))
