# Origen V64 • ChatGPT Free aur fixed URL

## Pehle account check karo

ChatGPT web par Plugins ya Apps mein **Add custom MCP server** check karo. OpenAI ki [account requirements](https://help.openai.com/en/articles/12584461) mein Free plan par custom MCP access listed nahi hai. Purana connector dikhna aur naya endpoint add karne ka access alag ho sakta hai. Agar option nahi hai to tunnel setup skip karo. Apna working connector tab tak mat hatao jab tak naya setup verify na ho.

### ChatGPT Free par manual workflow

Node.js 24 LTS aur full ZIP extract karne ke baad PowerShell ko Origen_V64 folder mein kholo. Doosri Studio window pehle band karo.

1. Trusted external MCP server add karna ho to ek baar `.\HUB.cmd` chalao. A → short name → server address ya trusted program → CONNECT. Pehle se connected server dobara add karne ki zaroorat nahi hai. Native editor ke liye [adapter setup](STUDIO_GUIDE.md) follow karo.
2. `.\FREE.cmd` ya Linux mein `node free.mjs` chalao. Ye local paste mode kholta hai. Direct connection saved ho to SWITCH uski preference badlega. Enter dabane par purani preference rahegi. Ye launcher koi tunnel start ya stop nahi karta.
3. Private Studio link isi PC par kholo. Prompt padh kar hi Copy prompt dabao. Kisi MCP tool ke liye Find tools se relevant route aur schema dekho. Sirf zaroori metadata chat mein share karo. Studio URL, tickets, passwords aur keys kabhi share mat karo.
4. Normal ChatGPT chat mein prompt paste karo aur apna kaam likho. Example ke liye “Blender mein 1 metre ka orange cube banao. Sirf Origen scene JSON do.”
5. Reply ka JSON Studio mein paste karo. Check plan → Send for local review → exact action verify karo. MCP ke liye Approve and run ya editor ke liye Approve plan ke baad adapter chalao. Result check karke hi chat mein copy karo.

Ye manual workflow hai. ChatGPT Free se direct MCP calls nahi hoti. Origen ke liye Codex, domain, API key ya tunnel nahi chahiye. ChatGPT aur doosri services ki apni limits rahengi.

## Pehle jaisa direct connection, fixed address ke saath

Ye route sirf tab use karo jab ChatGPT account mein custom MCP aur OAuth ki permission ho. Ye deployment guide hai. Koi public service apne aap start nahi hoti.

[Cloudflare Quick Tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) har baar naya trycloudflare.com hostname banata hai. [ngrok Free](https://ngrok.com/docs/gateway/domains#dev-domains) har account ko ek fixed dev domain deta hai. Apna domain kharidne ki zaroorat nahi hai. [Free limits](https://ngrok.com/docs/pricing-limits/free-plan-limits) mein abhi 1 GB outbound data aur 20,000 HTTP requests har mahine hain. Browser mein ngrok ka Visit page aa sakta hai. OAuth login ko apne account se test karo.

### Ek baar

1. [ngrok ka Windows setup](https://dashboard.ngrok.com/get-started/setup/windows) follow karo. Agent ko apne free account se link karo. Apna assigned hostname Domains mein dekho. Token ko chat, source, command history ya screenshots mein mat rakho.
2. [V64 owner bridge](Core/OWNER62.md) ka authenticated ChatGPT profile use karo. Ismein pinned Python environment, private state, GitHub OAuth app, owner identity, Node fingerprint aur approved client chahiye. Credentials local secret manager se supply karo. Purana issuer badalne par OAuth redirect, audience aur enrollment phir verify karo. GitHub app ka callback aam taur par /auth/callback hota hai. Actual installed provider ka exact callback confirm karo.
3. PowerShell mein ORIGEN_PUBLIC_URL ko apne assigned HTTPS origin par set karo. Ismein /mcp ya trailing slash mat jodo. Ye non-secret setting apne approved startup profile mein rakh sakte ho. Example hostname ko replace karna hai.

```powershell
$env:ORIGEN_PUBLIC_URL = 'https://your-assigned-name.ngrok-free.dev'
```

4. Bridge ke liye reviewed environment mein Core folder se `python -B owner_sdk62.py --chatgpt` local test hai. Actual service ke liye `python -B chat_https64.py` hai. Missing checks ko resolve karo. Service ko 127.0.0.1:8767 par sirf OAuth-protected MCP aur login routes serve karne chahiye. Website, Studio, editor, ya koi doosra local port expose mat karo.
5. Alag terminal mein Origen_V64 se `.\FIXED.cmd` ya Linux mein `node free.mjs fixed` chalao. Agar naya install hai to pehle HUB.cmd chalao. Private Studio link mein ChatGPT → Direct · Owner HTTPS + OAuth → Connect karo. LINK_CHATGPT.cmd alag OpenAI tunnel ke liye hai. Is route mein use skip karo.
6. Sirf owner service aur OAuth settings ki local verification ke baad neeche wali command chalane par service internet se reachable hogi. Normal unauthenticated local server ko kabhi forward mat karo.

```powershell
ngrok http http://127.0.0.1:8767 --inspect=false
```

7. Forwarding ka HTTPS origin step 3 se exact match hona chahiye. ChatGPT mein naya connector banate waqt isi origin ke end mein /mcp lagao, OAuth ke saath sign in karo aur local owner enrollment verify karo. App ko private rakho. Test prompt bhejo “Use Origen. Call origen_ping and origen_find_tools with {}. List connected servers and counts. Do not run any edit.” Response mein enabled true aur apne expected counts check karo.

### Agli baar

Wahi ngrok account aur dev domain use karo. OAuth gateway, Studio ka HTTPS mode aur ngrok running hone chahiye. `FIXED.cmd` previously saved HTTPS mode restore karta hai. Agar mode badla ho, access revoke hua ho ya Studio paused ho to dobara confirmation chahiye. Fixed URL se har restart par naya connector banane ki URL wali wajah hat jaati hai. Provider auth, expiring enrollment aur plan restrictions phir bhi apply hote hain. Tunnel band karne ke liye ngrok terminal mein Ctrl+C dabao. Studio ko alag se band karo. Free domain public address hai. Sirf OAuth-protected service chalao.

Agar Cloudflare hi rakhna ho to [Workers VPC](https://developers.cloudflare.com/workers-vpc/get-started/) aur workers.dev par ek fixed Worker address ka option bhi hai. VPC open beta mein free hai. Cloudflare account, private service binding aur Worker deployment alag se chahiye. Dono hosted options ka live test is build mein nahi hua.


## Quota aur sign-in

- ChatGPT, ngrok, GitHub aur connected tools ke limits alag hain. Ek message se multiple HTTP calls ho sakti hain. [ngrok usage](https://dashboard.ngrok.com/usage) mein actual number dekho. Repeated status checks aur har prompt par poora catalog fetch karna avoid karo. Local Studio ka 127.0.0.1 refresh apne aap ngrok se nahi guzarta.
- [GitHub OAuth API](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) mein aam taur par 5,000 authenticated REST requests per hour per user hain. Shared quota aur secondary limits bhi apply ho sakti hain. Origen ka FastMCP GitHub provider user aur scope verify karne ke liye multiple GitHub API calls kar sakta hai. Ye login screen khulne se alag hai.
- [FastMCP](https://gofastmcp.com/servers/auth/oauth-proxy) mein client registrations default encrypted storage mein rehte hain. Same user, stable private FASTMCP_HOME, same GitHub OAuth app, current secret aur same HTTPS origin maintain karo. Stable origin ke saath callback /auth/callback, resource /mcp aur ChatGPT connector ki entry same rakho. Working state ko delete ya reset mat karo. Compromised secret ko rotate karna zaroori hai.
- V64 ka local enrollment default 7 din hai. Expiry, revocation ya policy badalne par review ya sign-in dobara ho sakta hai. 429 par Retry-After follow karo. Sirf rate limit ki wajah se dobara OAuth setup mat karo. OAuth verification ya approvals disable mat karo.
