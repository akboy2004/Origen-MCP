import path from 'node:path';
import fs from 'node:fs/promises';
import {safeName,validateConfig} from './config.mjs';
import {readRegular} from './admin.mjs';
const definitions=[
 ['blender','Blender MCP','stdio','https://github.com/ahujasid/mcp-for-blender','Use the exact installed command from the reviewed upstream configuration. Blender add-on must already be running.'],
 ['unity','MCP for Unity','both','https://github.com/CoplayDev/unity-mcp','Copy the current Unity MCP package connection command or endpoint.'],
 ['unreal','Unreal MCP','stdio','https://github.com/chongdashu/unreal-mcp','Use a reviewed version and start its matching Unreal plugin in a disposable project.'],
 ['godot','Godot MCP','stdio','https://github.com/Coding-Solo/godot-mcp','Use the installed server entrypoint and the appropriate Godot executable configuration.'],
 ['playwright','Playwright MCP','stdio','https://github.com/microsoft/playwright-mcp','Use the installed CLI entrypoint and a dedicated browser profile.'],
 ['filesystem','Filesystem MCP','stdio','https://github.com/modelcontextprotocol/servers','Pass only explicitly approved absolute workspace directories to the installed server.'],
 ['git','Git MCP','stdio','https://github.com/modelcontextprotocol/servers','Use the installed Python server; restrict it to a disposable repository.'],
 ['custom','Custom MCP','both',null,'Supply the exact reviewed configuration for a compatible MCP server.']
];
export const recipes=Object.freeze(definitions.map(([id,name,transport,url,guide])=>Object.freeze({id,name,transport,url,guide})));
export function createRecipe(kind,settings){const r=recipes.find(x=>x.id===kind);if(!r)throw Error('Unknown integration recipe');if(!settings||!safeName(settings.id??kind))throw Error('Invalid integration ID');const transport=settings.transport??(r.transport==='both'?'stdio':r.transport);if(r.transport!=='both'&&transport!==r.transport)throw Error('Recipe transport unsupported');const s={id:settings.id??kind,transport,enabled:false,tools:{},pins:{}};
 if(transport==='stdio'){s.command=settings.command;s.args=settings.args??[];if(settings.cwd!==undefined)s.cwd=settings.cwd;if(settings.envAllow!==undefined)s.envAllow=settings.envAllow;}
 else if(transport==='http'){s.url=settings.url;if(settings.tokenEnv!==undefined)s.tokenEnv=settings.tokenEnv;}else throw Error('Invalid transport');
 if(settings.limits!==undefined)s.limits=settings.limits;validateConfig({servers:[s]});return s;
}
export async function loadRecipe(kind,file){return createRecipe(kind,JSON.parse((await readRegular(file,65536)).toString('utf8')));}
export async function checkRecipe(s){const issues=[];if(s.transport==='stdio'){try{if(!(await fs.stat(s.command)).isFile())throw Error();if(process.platform!=='win32')await fs.access(s.command,1);}catch{issues.push('Executable missing or not executable');}if(s.cwd)try{if(!(await fs.stat(s.cwd)).isDirectory())throw Error();}catch{issues.push('Working directory missing');}for(const k of s.envAllow??[])if(!Object.hasOwn(process.env,k))issues.push('Missing environment variable: '+k);}else if(s.tokenEnv&&!Object.hasOwn(process.env,s.tokenEnv))issues.push('Missing credential environment variable: '+s.tokenEnv);
 return {id:s.id,transport:s.transport,ready:issues.length===0,issues,verifiedConnection:false};}
