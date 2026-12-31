// A curated reference catalog. No automatic download or execution.
export const catalog=Object.freeze([
 {id:'blender',name:'Blender MCP',url:'https://github.com/ahujasid/mcp-for-blender',setup:'Install the reviewed, version-pinned Python package and Blender add-on. Use the generated stdio configuration.',risk:'Python execution can exceed gateway policy; do not approve generic execution tools.'},
 {id:'unity',name:'MCP for Unity',url:'https://github.com/CoplayDev/unity-mcp',setup:'Use the actual Unity package settings to obtain stdio or Streamable HTTP configuration.',risk:'Scene and script editing can change project state.'},
 {id:'playwright',name:'Playwright MCP',url:'https://github.com/microsoft/playwright-mcp',setup:'Install a reviewed version; use isolated browser contexts and dedicated test profiles.',risk:'Browser actions may transmit data or change remote records.'},
 {id:'filesystem',name:'Filesystem MCP',url:'https://github.com/modelcontextprotocol/servers',setup:'Use the verified package entrypoint with explicitly approved directories.',risk:'Read tools may expose sensitive content; upstream restrictions are not an OS sandbox.'},
 {id:'git',name:'Git MCP',url:'https://github.com/modelcontextprotocol/servers',setup:'Use a reviewed release and a disposable local repository for initial tests.',risk:'Git tools can modify or disclose source code.'}
]);
