import assert from 'node:assert/strict';
import {readdirSync,readFileSync,lstatSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {sep} from 'node:path';
process.chdir(fileURLToPath(new URL('./presentation/',import.meta.url)));
assert(!lstatSync('.').isSymbolicLink());
const required=['fonts','fonts/hanken-OFL.txt','fonts/newsreader-OFL.txt','fonts/hanken.woff2','fonts/newsreader.woff2','study.png','frame.css','navigation.css','workspace.css','nav.js'];
assert.deepEqual(readdirSync('.',{recursive:true}).map(name=>name.split(sep).join('/')).sort(),required.sort());
for(const name of required){
  const st=lstatSync(name);
  assert(!st.isSymbolicLink());
  if(name==='fonts'){assert(st.isDirectory());continue;}
  assert(st.isFile() && st.size>50);
  const data=readFileSync(name);
  if(name.endsWith('.woff2')) assert.equal(data.toString('ascii',0,4),'wOF2');
  if(name.endsWith('.png')) assert.equal(data.subarray(0,8).toString('hex'),'89504e470d0a1a0a');
  if(name.endsWith('.css')){
    const css=data.toString();
    assert(!/@import\s|url\(\s*['"]?(?:https?:|\/\/)/i.test(css));
    for(const [,link] of css.matchAll(/url\(\s*['"]?([^\s'")]+)['"]?\s*\)/g)){
      if(!link.startsWith('data:')) assert(required.includes(link.replace(/^\/folio\/|^\.\//,'')),'Missing asset '+link);
    }
  }
}
execFileSync(process.execPath,['--check','nav.js']);
console.log('Verified Bindsight public presentation assets.');
