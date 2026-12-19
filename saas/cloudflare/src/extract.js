import {chunkPages} from './core.js';
export async function extract(file) {
  if(!file||file.size<1||file.size>5_000_000)throw new Error("invalid_document");
  const name=file.name,bytes=await file.arrayBuffer();
  if(bytes.byteLength<1||bytes.byteLength>5_000_000||name.length>255||/[\\/\x00-\x1f]/.test(name)||! /\.(pdf|docx|txt|md)$/i.test(name))throw new Error('invalid_document');
  const ext=name.split('.').pop().toLowerCase();let pages=[];
  if(ext==='pdf'){
    const {getDocument,GlobalWorkerOptions}=await import('pdfjs-dist');
    const {default:worker}=await import('pdfjs-dist/build/pdf.worker.min.mjs?url');
    GlobalWorkerOptions.workerSrc=worker;
    const task=getDocument({data:new Uint8Array(bytes.slice(0)),isEvalSupported:false,useSystemFonts:true,disableFontFace:true});
    try {
      const pdf=await task.promise;if(pdf.numPages>150)throw new Error('document_limit');
      for(let i=1;i<=pdf.numPages;i++){const page=await pdf.getPage(i);const content=await page.getTextContent();pages.push(content.items.map(x=>x.str||'').join(' '));page.cleanup()}
    }finally{await task.destroy()}
  }else if(ext==='docx'){
    const {unzipSync}=await import('fflate');
    let total=0;
    const out=unzipSync(new Uint8Array(bytes),{filter:f=>{total+=f.originalSize;if(total>25_000_000)throw new Error('document_limit');return f.name==='word/document.xml'}});
    if(!out['word/document.xml'])throw new Error('invalid_document');
    const doc=new DOMParser().parseFromString(new TextDecoder().decode(out['word/document.xml']),'application/xml');
    if(doc.querySelector('parsererror'))throw new Error('invalid_document');
    pages=[Array.from(doc.getElementsByTagNameNS('http://schemas.openxmlformats.org/wordprocessingml/2006/main','p')).map(p=>Array.from(p.getElementsByTagNameNS('http://schemas.openxmlformats.org/wordprocessingml/2006/main','t')).map(t=>t.textContent).join('')).join('\n')];
  }else {
    try{pages=[new TextDecoder('utf-8',{fatal:true}).decode(bytes)]}catch{pages=[new TextDecoder('windows-1252').decode(bytes)]}
  }
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
  return {doc_name:name,doc_hash:hash,source_bytes:bytes.byteLength,chunks:chunkPages(pages,ext==='pdf')};
}
