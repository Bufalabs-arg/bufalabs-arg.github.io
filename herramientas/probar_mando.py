# FRIDAY — BufaLabs. Copyright © 2026 BufaLabs. Todos los derechos reservados.
#
# Este archivo es parte de FRIDAY. No se autoriza copiarlo, modificarlo, redistribuirlo ni
# usarlo como base de otro producto, ni total ni parcialmente, sin permiso escrito de BufaLabs.
# Que el codigo sea legible no implica permiso de uso.

"""Abre el mando de verdad en un navegador y revisa que cada clave vea solo lo suyo.

Por qué existe: el mando tiene botones que apagan la inteligencia de TODAS las FRIDAY y que les
mandan un mensaje a todas. Desde el servidor 3.8 hay una clave por persona, y la del que trabaja
con nosotros no abre esas cosas. Que el servidor diga «no» está bien, pero mostrarle un botón que
va a fallar es mentirle: estas pruebas miran que el botón directamente no esté.

Se arma un servidor de mentira (las respuestas salen de acá, no de Cloudflare) y se mira la página
con los ojos del navegador: qué pestañas quedan, qué tarjetas quedan.

    python herramientas/probar_mando.py
"""

import asyncio
import json
import os
import sys

PAGINA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'mando', 'index.html')

# Las ocho cosas que el mando le puede pedir al servidor.
TODO = ['estado', 'tareas', 'informes/borrar', 'errores/borrar', 'mensaje', 'config', 'siesta', 'llaves']

# Un estado como el que manda el servidor de verdad, con lo mínimo para que la página se dibuje.
BASE = {
    'ok': True, 'rev': '3.8', 'hoy': '2026-12-03', 'desde': 1764000000000,
    'dias': [{'dia': '2026-12-03', 'gente': 3, 'chat': 10, 'oido': 2, 'voz': 1, 'yt': 0, 'pc': 2, 'celu': 1, 'casa': 0}],
    'hoyD': {'gente': 3, 'chat': 10, 'oido': 2, 'voz': 1, 'yt': 0, 'pc': 2, 'celu': 1, 'casa': 0},
    'semana': 3, 'cupos': [], 'links': [], 'avisos': {'subs': 0, 'horas': 0}, 'errores': [], 'informes': [],
    'siesta': None, 'siestaProg': None, 'mensaje': None, 'apps': [], 'cuentas': {'n': 0, 'hoy': 0, 'bytes': 0},
    'config': {'modelo': 'llama-3.3-70b-versatile', 'forzar': False, 'respaldo': True, 'voz': True, 'yt': True,
               'informes': True, 'cupo': {'chat': 100, 'oido': 50, 'voz': 50, 'yt': 20}, 'cupos': {}},
    'modelos': [{'id': 'llama-3.3-70b-versatile', 'nombre': 'Llama 3.3'}], 'tareas': [],
    'bitacora': [{'at': '2026-12-03T10:00:00Z', 'quien': 'jota', 'que': 'problemas limpiados', 'det': ''}],
    'enlaces': {'db': True, 'ai': True, 'llaves': 1, 'gemini': True}, 'fallas': [],
}

CON_PODER = ['siesta', 'mensaje', 'config', 'errores/borrar', 'informes/borrar', 'llaves']

mal = 0


def ok(cumple, que):
    global mal
    print(('bien: ' if cumple else 'MAL:  ') + que)
    if not cumple:
        mal += 1


async def entrar(pw, estado):
    """Abre el mando con un servidor de mentira y devuelve qué quedó a la vista."""
    nav = await pw.chromium.launch()
    pag = await (await nav.new_context()).new_page()
    roto = []
    pag.on('pageerror', lambda e: roto.append(str(e)))

    async def contestar(route):
        u = route.request.url
        if '/admin/estado' in u:
            cuerpo = json.dumps(estado)
        elif '/ping' in u:
            cuerpo = '{"v":"3.8","rev":"3.8"}'
        else:
            cuerpo = '[]'
        await route.fulfill(status=200, content_type='application/json', body=cuerpo)

    await pag.route('**/*', lambda r: asyncio.ensure_future(contestar(r)) if not r.request.url.startswith('file:') else r.continue_())
    await pag.goto('file://' + PAGINA)
    await pag.fill('#clave', 'una-clave')
    await pag.click('#fEntrar .btn')
    await pag.wait_for_selector('#app:not(.oculto)', timeout=10000)
    await pag.wait_for_timeout(900)

    tabs = await pag.eval_on_selector_all('.tabs button[data-t]', "es=>es.filter(e=>!e.classList.contains('oculto')).map(e=>e.dataset.t)")
    cosas = {}
    for q in CON_PODER:
        cosas[q] = await pag.eval_on_selector_all(f'[data-poder="{q}"]', "es=>es.filter(e=>!e.classList.contains('oculto')).length")
    srv = await pag.eval_on_selector('#srv', 'e=>e.innerHTML')
    bita = await pag.eval_on_selector('#bita', 'e=>e.innerHTML')
    await nav.close()
    ok(not roto, 'la página no se rompió' + (' — ' + roto[0] if roto else ''))
    return tabs, cosas, srv, bita


def conPoderes(poderes, quien):
    e = dict(BASE)
    e['quien'] = quien
    e['puede'] = {q: (q in poderes) for q in TODO}
    return e


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        print('— la clave del dueño')
        t, c, srv, bita = await entrar(pw, conPoderes(TODO, 'dueño'))
        ok(t == ['inicio', 'control', 'problemas', 'tareas', 'crecer', 'sistema'], f've las seis pestañas ({t})')
        ok(all(v > 0 for v in c.values()), f'y todo lo que toca el servidor ({c})')
        ok('Entraste como' in srv and 'dueño' in srv, 'la página dice con qué clave entró')
        ok('jota' in bita, 'y la bitácora dice quién hizo cada cosa')

        print('\n— la clave del que trabaja con nosotros: mira, anota tareas y limpia')
        t, c, srv, _ = await entrar(pw, conPoderes(['estado', 'tareas', 'informes/borrar', 'errores/borrar'], 'jota'))
        ok('control' not in t, f'no ve Control, que es donde se apaga todo ({t})')
        ok({'inicio', 'problemas', 'tareas'} <= set(t), 'sí ve Inicio, Problemas y Tareas')
        ok(c['siesta'] == 0, 'no puede apagar la inteligencia de todas las FRIDAY')
        ok(c['mensaje'] == 0, 'no puede mandarle un mensaje a todas las FRIDAY')
        ok(c['config'] == 0, 'no puede cambiar los ajustes del servidor')
        ok(c['llaves'] == 0, 'no puede probar las llaves de los proveedores')
        ok(c['errores/borrar'] > 0 and c['informes/borrar'] > 0, 'sí puede marcar como arreglado lo que arregló')
        ok('jota' in srv, 'y la página dice que entró como jota')

        print('\n— una clave de solo mirar')
        t, c, _, _ = await entrar(pw, conPoderes(['estado'], 'ana'))
        ok('control' not in t and 'tareas' not in t, f'solo las pestañas de mirar ({t})')
        ok(all(v == 0 for v in c.values()), f'y ningún botón que toque el servidor ({c})')

        print('\n— un servidor viejo, que no dice qué puede cada clave')
        t, c, _, _ = await entrar(pw, BASE)
        ok(len(t) == 6, f'queda todo como antes, sin esconder nada ({t})')
        ok(all(v > 0 for v in c.values()), f'y con todos los botones ({c})')

    print(f'\n{mal} MAL' if mal else '\ntodo bien')
    sys.exit(1 if mal else 0)


if __name__ == '__main__':
    asyncio.run(main())
