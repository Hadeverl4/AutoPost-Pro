import sys,json,urllib.request,urllib.error,http.cookiejar
payload=json.load(sys.stdin)
base="http://127.0.0.1:18082"
jar=http.cookiejar.CookieJar()
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
session_cookie=None
def req(path,body=None):
    global session_cookie
    data=None if body is None else json.dumps(body).encode()
    headers={"Origin":"https://autopost-auth-service.hyperixl.id.vn","Content-Type":"application/json"}
    if session_cookie:
        headers["Cookie"]=session_cookie
    r=urllib.request.Request(base+path,data=data,headers=headers,method="POST" if body is not None else "GET")
    try:
        with client.open(r,timeout=6) as response:
            if path=="/api/auth/login":
                raw=response.headers.get("Set-Cookie","")
                session_cookie=raw.split(";",1)[0] if raw.startswith("autopost_accounts_session=") else None
            return response.status,json.load(response)
    except urllib.error.HTTPError as error:
        return error.code,{}
code,logged=req("/api/auth/login",payload)
if code!=200 or logged.get("user",{}).get("role")!="ADMIN":
    print("LOGIN_FAILED",code)
    sys.exit(2)
status,session=req("/api/auth/session")
if status!=200 or not session.get("authenticated"):
    print("SESSION_FAILED",status)
    sys.exit(2)
status,me=req("/api/auth/me")
if status!=200 or me.get("user",{}).get("role")!="ADMIN":
    print("ROLE_FAILED",status)
    sys.exit(2)
print("LOGIN_OK SESSION_OK ADMIN_ROLE_OK")
