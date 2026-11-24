"""Private SSH-only verification of migrated QA ADMIN credentials.

No passwords/tokens on command line, file, history or chat. Requires existing
Windows SSH alias hyperix-server and loopback-only Ubuntu staging service.
"""
import getpass
import json
import subprocess
import sys

EMAIL = "qa-admin-01@example.invalid"
ORIGIN = "https://autopost-auth-service.hyperixl.id.vn"

REMOTE = r"""import sys,json,urllib.request,urllib.error,http.cookiejar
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
"""
def main():
    password=getpass.getpass("Password for migrated QA ADMIN (hidden): ")
    if not password:
        return 2
    payload=json.dumps({"email":EMAIL,"password":password})
    del password
    # Send the program via stdin wrapper? Do not mix code and secret payload.
    # Execute the pre-installed audited checker on Ubuntu instead.
    command=["ssh","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
             "hyperix-server", "sudo -n runuser -u autopoststage -- python3 /opt/autopost-accounts/tools/check_admin_login.py"]
    try:
        outcome=subprocess.run(command,input=payload,text=True,
                               capture_output=True,timeout=20,check=False)
    except (OSError,subprocess.TimeoutExpired):
        print("SSH verification unavailable.")
        return 2
    finally:
        del payload
    if outcome.returncode:
        safe_lines = {"LOGIN_FAILED 401", "LOGIN_FAILED 403", "LOGIN_FAILED 429",
                      "LOGIN_FAILED 500", "LOGIN_FAILED 503",
                      "SESSION_FAILED 401", "SESSION_FAILED 200",
                      "ROLE_FAILED 401", "ROLE_FAILED 403", "ROLE_FAILED 200"}
        status = next((line.strip() for line in outcome.stdout.splitlines()
                       if line.strip() in safe_lines), None)
        print(status or "SSH or checker execution failed (no credential details shown).")
        print("Verification failed; no account data changed.")
        return 2
    print(outcome.stdout.strip())
    return 0

if __name__=="__main__":
    raise SystemExit(main())
