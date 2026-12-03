// FRIDAY — BufaLabs. Copyright © 2026 BufaLabs. Todos los derechos reservados.
//
// Este archivo es parte de FRIDAY. No se autoriza copiarlo, modificarlo, redistribuirlo ni
// usarlo como base de otro producto, ni total ni parcialmente, sin permiso escrito de BufaLabs.
// Que el codigo sea legible no implica permiso de uso.

// El corte del micrófono de la página publicada.
//
// Por qué existe. El corte decide qué se le manda a Whisper y qué no. Había una función para
// BAJARLO (cuando te escuchábamos más bajito que él) y ninguna para subirlo, así que una vez bajo
// quedaba bajo para siempre. En la compu de Pedro quedó en 0.003 con el modo «cerca», cuyo corte
// propio es 0.02: casi siete veces más abajo. Con eso cada tecla, el ventilador y la tele pasaban
// el corte y se iban a Whisper, que sobre ruido devuelve cosas como «¡Gracias!» o «¡Feliz
// cumpleaños!». El filtro de más adelante las tiraba a todas, pero FRIDAY estaba escuchando todo
// el tiempo, y eso se nota.
//
// Esta prueba saca de la página PUBLICADA las tres funciones del corte y les pasa los números que
// había de verdad en esa compu.
//
//     node herramientas/probar_corte_microfono.mjs

import { readFileSync, writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const sitio = dirname(dirname(fileURLToPath(import.meta.url)));

// Cuál es la página que está publicada ahora: lo dice el aviso de actualización, no el nombre de
// una carpeta. Así la prueba siempre mira la que le llega a la gente.
const aviso = JSON.parse(readFileSync(join(sitio, 'actualizaciones', 'friday.json'), 'utf8'));
const version = JSON.parse(Buffer.from(aviso.datos, 'base64').toString('utf8')).completa;
const pagina = join(sitio, 'actualizaciones', 'v' + version, 'friday.html');
console.log('la página publicada es la ' + version);

const html = readFileSync(pagina, 'utf8');
const desde = html.indexOf('function micThr(){');
const hasta = html.indexOf('\n}', html.indexOf('function micCorteSubir(){')) + 2;
if (desde < 0 || hasta <= 1) {
  console.error('MAL: no encontré las funciones del corte en la página. ¿Les cambiaron el nombre?');
  console.error('     Si se renombraron a propósito, hay que actualizar esta prueba, no borrarla.');
  process.exit(1);
}

// Se las saca de la página y se las corre sueltas, con lo mínimo alrededor para que no se queje.
const recorte = join(mkdtempSync(join(tmpdir(), 'corte-')), 'c.mjs');
writeFileSync(recorte, [
  'export let S = {}, stt = { floor: 0 };',
  'export function pon(ajustes, ruido) { S = ajustes; stt.floor = ruido; }',
  'function oidoLog() {}',
  'function micUI() {}',
  'const store = { set() {} };',
  html.slice(desde, hasta),
  'export { micThr, micCorteBajar, micCorteSubir };',
].join('\n'));

const { pon, micThr, micCorteBajar, micCorteSubir } = await import('file://' + recorte);

let mal = 0;
const ok = (cumple, que) => { console.log((cumple ? 'bien: ' : 'MAL:  ') + que); if (!cumple) mal++; };
const igual = (a, b) => Math.abs(a - b) < 1e-9;

// Los techos de cada modo: el corte que tendría si nadie lo hubiera tocado.
const TECHOS = [['alta', 0.008], ['normal', 0.012], ['cerca', 0.02]];

console.log('\n— el caso de verdad: modo «cerca», corte medido 0.003, cuarto con ruido');
pon({ micMode: 'cerca', micCorte: 0.003 }, 0.004);
const conRuido = micThr();
ok(conRuido >= 0.004 * 1.8 - 1e-9, `el corte no queda por debajo del ruido del cuarto (quedó ${conRuido.toFixed(4)})`);
ok(conRuido <= 0.02, 'y nunca pasa el corte propio del modo');

console.log('\n— en silencio el corte medido sigue mandando, como antes');
pon({ micMode: 'cerca', micCorte: 0.003 }, 0.0005);
ok(igual(micThr(), 0.003), `vale 0.003 (quedó ${micThr().toFixed(4)})`);

console.log('\n— subirlo: de a poco, y hasta el techo del modo');
for (const [modo, techo] of TECHOS) {
  const s = { micMode: modo, micCorte: 0.003 };
  pon(s, 0.0005);
  let pasos = 0;
  while (micCorteSubir() && pasos < 100) pasos++;
  ok(pasos > 1 && pasos < 20, `modo «${modo}»: sube de a poco y para (${pasos} pasos)`);
  ok(igual(s.micCorte, techo), `modo «${modo}»: termina en ${techo} (quedó ${s.micCorte})`);
  ok(micCorteSubir() === false, `modo «${modo}»: y arriba no sigue subiendo`);
}

console.log('\n— lo que no tiene que tocar');
const sinCorte = { micMode: 'cerca' };
pon(sinCorte, 0.0005);
ok(micCorteSubir() === false, 'si nadie bajó el corte, no hay nada que subir');
ok(sinCorte.micCorte === undefined, 'y no se lo inventa');

console.log('\n— y bajar sigue funcionando: hablaste bajito de verdad');
const bajo = { micMode: 'cerca' };
pon(bajo, 0.001);
ok(micCorteBajar(0.006, 'la prueba') === true, 'si sonás más bajo que el corte, lo baja');
ok(bajo.micCorte >= 0.0025, `pero nunca por debajo de 0.0025 (quedó ${bajo.micCorte.toFixed(4)})`);

console.log(mal ? `\n${mal} MAL` : '\ntodo bien');
process.exit(mal ? 1 : 0);
