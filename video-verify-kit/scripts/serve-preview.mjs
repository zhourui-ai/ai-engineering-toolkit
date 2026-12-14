import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
const root=fs.realpathSync(process.argv[2]||process.cwd());
const port=Number(process.argv[3]||3350);
const types={'.html':'text/html; charset=utf-8','.mp4':'video/mp4','.webm':'video/webm','.wav':'audio/wav','.jpg':'image/jpeg','.png':'image/png','.srt':'text/plain; charset=utf-8','.json':'application/json; charset=utf-8'};
http.createServer((req,res)=>{
 try{
  const rel=decodeURIComponent(new URL(req.url,'http://localhost').pathname);
  const file=fs.realpathSync(path.resolve(root,'.'+(rel==='/'?'/preview.html':rel)));
  if(!file.startsWith(root+path.sep)||!fs.statSync(file).isFile()){res.writeHead(404);res.end();return;}
  const size=fs.statSync(file).size;let start=0,end=size-1;
  res.setHeader('Content-Type',types[path.extname(file)]||'application/octet-stream');res.setHeader('Accept-Ranges','bytes');
  if(req.headers.range){const m=/^bytes=(\d+)-(\d*)$/.exec(req.headers.range);if(!m){res.writeHead(416);res.end();return;}
   start=Number(m[1]);end=m[2]?Math.min(Number(m[2]),size-1):size-1;
   if(start>=size||end<start){res.writeHead(416,{'Content-Range':`bytes */${size}`});res.end();return;}
   res.writeHead(206,{'Content-Range':`bytes ${start}-${end}/${size}`,'Content-Length':end-start+1});
  }else res.writeHead(200,{'Content-Length':size});
  if(req.method==='HEAD')res.end();else fs.createReadStream(file,{start,end}).pipe(res);
 }catch{res.writeHead(404);res.end();}
}).listen(port,'127.0.0.1',()=>console.log(`Preview: http://127.0.0.1:${port}/preview.html`));
