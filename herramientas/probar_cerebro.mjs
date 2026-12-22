// ¿FRIDAY contesta? Saca de la página publicada la función que le habla al cerebro y la corre de
// verdad, con un cerebro de mentira: con el servidor de BufaLabs (sin llave) y con llave propia,
// con preguntas cortas y difíciles.
//
// Existe porque la 107.41 salió rota justo para los que no tenían llave: llegaba la respuesta y la
// página se rompía antes de decirla. Las pruebas de entonces usaban siempre llave propia.
import { readFileSync } from 'node:fs';
const m = JSON.parse(readFileSync('actualizaciones/friday-nueva.json', 'utf8'));
const d = JSON.parse(Buffer.from(m.datos, 'base64').toString());
const pag = process.argv[2] || 'actualizaciones/' + d.archivos.find(a => a.nombre === 'friday.html' || /friday\.html$/.test(a.url)).url;
const s = readFileSync(pag, 'utf8');
const a = s.indexOf('async function* readSSE('), b = s.indexOf('async function* groqStream('), c = s.indexOf('\n}\n', b) + 3;
if (a < 0 || b < 0) { console.error('MAL: no encuentro groqStream en ' + pag); process.exit(1); }
const correr = async (llave, tipo, largo) => {
  const S = { groqKey: llave, groqModel: 'openai/gpt-oss-120b' }, BUFIA = { LLAVE: 'bufalabs' };
  const sse = 'data: ' + JSON.stringify({ choices: [{ delta: { content: 'hola' } }] }) + '\n\ndata: [DONE]\n\n';
  const fetchFalso = async () => new Response(sse, { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
  const f = new Function('S', 'BUFIA', 'fetch', 'logAction', 'friendlyError', 'groqUltimoFalso',
    'let groqUltimo="";' + s.slice(a, c).replace(/let groqUltimo\b[^;]*;/, '') + '\nbrainTipo=arguments[6]; return groqStream(arguments[7], new AbortController().signal);');
  const msgs = [{ role: 'system', content: 'x'.repeat(largo) }, { role: 'user', content: 'hola' }];
  let t = ''; for await (const x of f(S, BUFIA, fetchFalso, () => {}, () => {}, 0, tipo, msgs)) t += x;
  return t;
};
let mal = 0;
for (const llave of ['bufalabs', 'gsk_prueba']) for (const tipo of ['charla', 'normal', 'dificil', 'pensar']) for (const largo of [2000, 23000, 32000]) {
  let r; try { r = await correr(llave, tipo, largo); } catch (e) { r = 'ERROR ' + (e.message || e); }
  if (r !== 'hola') { mal++; console.error(`MAL: ${llave} · ${tipo} · ${largo}: ${r}`); }
}
if (mal) process.exit(1);
console.log('ok  FRIDAY contesta (con y sin llave propia) · ' + pag);
