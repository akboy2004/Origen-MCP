# Origen MCP V64

**English setup** · [Full connection guide](CHATGPT.md) · [Chat, Claude and APIs](START_CHAT.md) · [GitHub servers](GITHUB_CONNECT.md)

[Connect a GitHub MCP from chat](GITHUB_CONNECT.md) · Send a public repository link and your task. Check the package in local Studio before installing. Includes upgrade steps for V64 Continue and V64 GitHub Connect.

[Start in two commands](START_CHAT.md) · Open **ADD_MCP.cmd** or run `.\ORIGEN.cmd servers`. Open the private link and paste a trusted URL, command, single-server JSON or supported GitHub repository. Review the source and connect once. Then run `.\ORIGEN.cmd claude` for Claude Desktop or `.\ORIGEN.cmd chat` for a manual handoff with any JSON-capable cloud chat. Use `.\ORIGEN.cmd ai` for direct requests with a supported cloud API key. Each send needs your confirmation and may cost money. These paths need no public tunnel. See the linked guide for optional Cloudflare setup.

[Non-commercial license](LICENSE.txt) · Commercial use of the original Origen work requires written permission. [Gateway MIT terms](Core/origen-mcp/LICENSE)

**Connect MCP · One active request for direct MCP connections**

Windows x64 par native acceptance baaki hai. Test ke liye alag standard account use karo. ZIP ka SHA-256 sender ke digest se match karo. [Purane version se migrate ya rollback](MIGRATION.md) aur [test results aur limitations](V64_NOTES.md) pehle dekh lo.

## ChatGPT aur doosre MCP agents

1. Trusted Node.js 24 LTS install karo. ZIP verify karke nayi folder mein extract karo aur CHECK.cmd chalao.
2. **ADD_MCP.cmd** kholo. Terminal mein diya private link isi PC par kholo. Apna MCP link ya command paste karo. **Review connection** mein details check karke **Connect server** dabao. Saare compatible tools automatically jud jayenge. **Saved servers** mein search aur disconnect kar sakte ho.
3. Direct ChatGPT ke liye [CHATGPT.md](CHATGPT.md) mein account access aur official private tunnel ke steps follow karo. **LINK_CHATGPT.cmd** ek baar chalao. PC par private Studio link kholo aur Connect dabao. ChatGPT mein wahi private tunnel add karo. Agli baar sirf **CHATGPT.cmd** chalao. Bina API key ke manual paste mode bhi hai.
4. ChatGPT ko bolo **“Origen se origen_find_tools call karo aur connected servers aur tool counts dikhao.”** Kaam batane par Studio mein server, tool aur arguments check karo. Approve and run ke baad result verify karo aur Share result dabao.
5. Doosre MCP clients ke liye OPTIONS.cmd → 6 ka exported snippet use karo. STUDIO.cmd open rakho. Ek baar mein ek Studio window chalegi. [Session continue karne ke steps](SESSION.md)

## Optional Codex registration

Windows par **SETUP.cmd** se Node.js check ya WinGet ke through install kar sakte ho. Iske liye local confirmation zaroori hai. [V64 ke changes](V64_NOTES.md) mein 26 tools aur test limits hain.

Trusted Node.js 24 LTS recommended. Local setup ko Python, paid API key, GitHub login ya tunnel nahi chahiye. Agar Codex pehle se chal raha hai to use band karo. ZIP ka poora folder apne private local folder mein extract karo.

1. **CONNECT.cmd** kholo. Folder aur config location dekho. **Y** type karke Enter dabao. Enter alone cancels. **M** se options khulte hain.
2. Registration success ke baad Codex dobara kholo. Bolo **“origen-v64 se origen_ping aur origen_connection_health call karo.”** Ping mein connected aur health mein desktop 64 milna chahiye.

Codex ab server khud start kar sakta hai. Har session ke liye commands chalane ki zaroorat nahi hai. V64 ka alag folder Windows par `%LOCALAPPDATA%\OrigenMCP-V64` hai. Existing V55/V56/V60/V61/V62/V63 aur game files ki location change nahi hoti. Prior config ki private backup usi config folder mein banti hai. Usmein secrets ho sakte hain. Is ZIP ko kisi purane build ke upar extract mat karo. Windows x64 EXE optional unsigned test build hai. Windows security warnings bypass mat karo.

## AI badal kar kaam continue karo

Studio mein har client ka code match karo. Pehle client se origen_project_open, origen_project_read aur phir origen_project_save use karo. Notes review karne ke baad doosre client se same project open karo. Dusra code approve karne par pehle client ka project access band ho jata hai. Pehla pending task read karo. Purana editor command repeat mat karo. [Ready prompts aur examples](PROJECTS.md)

- PROJECTS.cmd ya menu 13 se project history, restore, delete aur local planning milegi.
- MAINTAIN.cmd ya menu 14 se software detect, repair aur uninstall karo. [Update guide](UPDATE.md)
- [Character guide](CHARACTER.md) mein Blender rig aur experimental Unreal workflows hain.

## Editor mein change kaise karna hai

Pehli baar [Studio guide](STUDIO_GUIDE.md) mein apne editor ka setup dekho. Starting mein test project use karo. **STUDIO.cmd** kholkar private link isi PC ke browser mein kholo. Web address mein approval key hai. Use share mat karo.

Codex mein bolo **“origen-v64 se origen_studio_capabilities padho. Blender ke liye RoadTest naam ka 2 metre lamba test box aur uski measurement ek scene request mein bhejo. Ticket private rakhna.”** Dashboard mein plan check karke approve karo. 120 seconds ke andar Blender mein **F3 → Origen Apply Reviewed Job** chalao. Result dekhkar Share result dabao. Unity aur Unreal ke instructions guide mein hain.

**TOOLS.cmd** se trusted local MCP editor ke multiple tools pair kar sakte ho. Is mode mein har actual call ka preview aur approval dashboard mein hota hai. **STUDIO_TEST.cmd** disposable fixtures par Studio aur dashboard tests chalata hai. Iske liye live editor ki zaroorat nahi hai.

[Blender F3 aur mesh safety](Core/BLENDER62.md) · [Unity, Unreal aur MetaHuman](Core/EDITORS62.md) · [Owner web aur phone](Core/OWNER62.md)

## Connection ya permission ki dikkat

| Control | Kaam |
|---|---|
| CHECK.cmd | Package, eight local protocol combinations, ping, PNG aur installed tools check karta hai. Install na ho to disposable folder use hota hai. Paired editor ya live ChatGPT login verify nahi hota. |
| OPTIONS.cmd → 3 | Ek trusted loopback MCP server ka known port do. Listed read-only status tool aur fingerprint review karo. Doosra port isi tarah add karo. Maximum 8 ports. Raw Blender socket aur sign-in waale HTTP endpoints ke liye yeh option nahi hai. |
| OPTIONS.cmd → 4 | V64 Codex entry aur uski pairings remove karo, preview aur Studio jobs pause karo aur pending jobs cancel karo. Codex restart karo. Existing exports aur remote logins alag se manage hote hain. |
| OPTIONS.cmd → 6 | Codex, Claude, Gemini, Cursor, VS Code aur generic settings export karo. Apne client mein sirf Origen entry merge karo. |
| OPTIONS.cmd → 8 / 9 | Requests pause aur cancel karo / nayi requests resume karo. Reconnect karne par purana pause yaad rahega. |
| OPTIONS.cmd → 10 | Private version ko retire karo. Folder aur local copies retained rahenge. |
| REMOTE_CHECK.cmd | Optional owner environment ke missing checks dekho. O offline hai. L sirf existing local owner service par permission aur discovery check karta hai. |
| OPTIONS.cmd → 11 / 12 | Studio dashboard aur tool pairing. |
| WINDOWS_TEST.cmd | Optional Windows user account mein disposable setup, DPAPI aur Job Object checks chalao. Trusted Python aur Node chahiye. |

Setup agar managed entry ya TOML conflict bataye to apni config overwrite mat karo. Option 6 ka snippet review karo. Editor offline ho ya tool fingerprint badla ho to uski trust settings review karo. Badle hue tool ko nayi approval dene ke liye purani pairing hatao aur phir pair karo. Sirf `origen_ping` ka success editor access ka proof nahi hai. Connected editor check karne ke liye `origen_status` aur uska paired status tool use karo.

## Screenshot ya PNG share karo

Codex mein bolo **“origen_image_request ko source unity ke saath call karo. Ticket private rakho.”** Source blender, unity, unreal, godot ya other ho sakta hai. Yeh ek label hai. Isse screen automatically capture ya upload nahi hoti.

**REVIEW.cmd** kholo, matching job select karo, lowercase **y** type karo aur apni local PNG ka absolute path do. PNG 8-bit RGB/RGBA, non-interlaced, maximum 1536 × 1536, input up to 4 MiB aur cleaned output up to 1,000,000 bytes hona chahiye. Metadata remove hota hai. Visible content, transparent pixels aur private details locally check karo. Share karne ke liye **RELEASE** likho. Wapas same client mein bolo **“Pichhle ticket ke saath origen_preview_collect call karke image dikhao.”**

Ticket 30 minute valid hai. Ticket wala client release ke baad ek baar collect kar sakta hai. Lost delivery ko replay nahi kiya jata. Ticket ya private paths dusron ko mat do. Ek window mein 24 jobs tak hain, cancelled aur collected jobs bhi count hote hain. Private job folders apne aap delete nahi hote. **d** se job deny hoti hai.

## Blender aur baaki editors

Codex mein bolo **“origen_preview_request se blender sphere, size_mm 800 aur color 377eae ki request karo.”** REVIEW.cmd mein job, trusted Blender executable aur hash check karo. Approved background process ek factory-empty scene use karta hai. Editable Blender output local rahta hai. Image release ke steps upar diye hain. Apne geometry-only Z-up OBJ ke liye `local_mesh` choose karo. Material, rig aur animation transfer supported nahi hain.

Unity aur Unreal ke liye [editor guide](Core/V56_CHECKPOINT.md#unity-and-unreal) mein diye gaye V56 capture helpers compatible hain. Sirf disposable scene mein test karo. MetaHuman source mesh helper inspection karta hai. Tracked Identity par local solve ke liye Studio ka alag action use karo. Kisi master game project ko test ke liye mat kholo.

Codex ke liye Linux par extracted root se `node Core/launch61.mjs quick` chalao. Menu ke liye `node Core/launch61.mjs menu` use karo. Local desktop aur ChatGPT web/mobile ki settings alag hain. [Advanced controls](ADVANCED.md) mein Unreal output folder import aur OAuth revocation ka guide hai. Live provider, Windows, editor aur remote checks ka current status ke liye [V64 audit](V64_NOTES.md) dekho. Is build ko public tunnel par expose mat karo.
