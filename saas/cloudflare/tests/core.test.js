import test from 'node:test';
import assert from 'node:assert/strict';
import {chunkPages,retrieve,verifiedReceipt,validPassword,validCode} from '../src/core.js';
test('PDF excerpts retain page numbers, bounded text and overlap',()=>{
 const chunks=chunkPages([Array.from({length:100},(_,i)=>'word'+i).join(' '),'next page'],true);
 assert.equal(chunks.length,3);assert.equal(chunks[1].content.split(' ')[0],'word70');assert.equal(chunks[2].page,2);
 assert.throws(()=>chunkPages([' '],false));assert.throws(()=>chunkPages(['x '.repeat(12601)],false));
});
test('lexical ranking accent-insensitive and rejects irrelevant results',()=>{
 const rows=[{content:'revisão de segurança e dados',chunk_id:'a'},{content:'controle financeiro',chunk_id:'b'}];
 assert.deepEqual(retrieve('Qual a revisao de seguranca?',rows).map(r=>r.chunk_id),['a']);
 assert.deepEqual(retrieve('futebol',rows),[]);
});
test('Asaas receipt verifies product, account, amount and settlement',()=>{
 const id='pay_123',aid='12345678-1234-4567-89ab-123456789abc';
 const p={id,status:'RECEIVED',deleted:false,value:39.9,externalReference:'PRIME-KA STARTER | '+aid};
 assert.equal(verifiedReceipt(p,id,aid,3990),true);
 for(const edited of [{status:'PENDING'},{deleted:true},{refunds:[{}]},{subscription:'sub'},{value:39.91},{externalReference:'CareerCompass',description:p.externalReference}])assert.equal(verifiedReceipt({...p,...edited},id,aid,3990),false);
});
test('auth credentials retain previous length/code checks',()=>{assert.equal(validPassword('123456789012'),true);assert.equal(validPassword('short'),false);assert.equal(validCode('123456'),true);assert.equal(validCode('abc123'),false)});
