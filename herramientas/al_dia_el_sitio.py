#!/usr/bin/env python3
# FRIDAY — BufaLabs. Copyright © 2026 BufaLabs. Todos los derechos reservados.
#
# Este archivo es parte de FRIDAY. No se autoriza copiarlo, modificarlo, redistribuirlo ni
# usarlo como base de otro producto, ni total ni parcialmente, sin permiso escrito de BufaLabs.
# Que el codigo sea legible no implica permiso de uso.

"""Poner el sitio al día con la versión que se acaba de publicar.

    python3 herramientas/al_dia_el_sitio.py

POR QUÉ EXISTE ESTO.

Pedro, mirando la página: «esta parte está viejísima, acordate de siempre subir versiones a la
página». Tenía razón: el sitio decía 106 versiones y contaba una historia que terminaba en la
v103, cuando FRIDAY ya iba por la 107.

Y «acordate» es exactamente la parte que no funciona. Publicar una versión son ocho pasos y el
noveno —tocar el sitio— es el único que no rompe nada si se olvida… hasta que pasan tres semanas
y el sitio miente. Un paso que depende de que alguien se acuerde no es un paso: es una deuda.

Así que lo hace el publicador, cada vez, sin preguntar. Lo que se puede sacar del aviso firmado
—el número de versión, el título, las novedades— sale de ahí, que es la única fuente que no puede
quedar vieja: es la misma que lee FRIDAY para actualizarse.

QUÉ TOCA, Y QUÉ NO.

Toca lo que es un dato: el número en la ficha para los buscadores, el cartelito de «Nuevo», y la
lista de novedades. No toca lo que es un texto escrito por alguien —cómo se explica FRIDAY, qué
hace, la historia del laboratorio—, porque eso no se puede generar y fingir que sí sería peor que
dejarlo viejo: sería dejarlo viejo y encima creer que está al día.
"""
import base64
import html
import json
import os
import re
import sys

MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio',
         'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']


def el_aviso(sitio):
    """Lo que dice el aviso firmado de la FRIDAY nueva."""
    p = os.path.join(sitio, 'actualizaciones', 'friday-nueva.json')
    if not os.path.exists(p):
        return None
    with open(p, encoding='utf-8') as f:
        return json.loads(base64.b64decode(json.load(f)['datos']))


def en_castellano(fecha):
    """2026-12-08 → «8 de diciembre»."""
    try:
        a, m, d = (int(x) for x in fecha.split('-'))
        return '%d de %s' % (d, MESES[m - 1])
    except Exception:
        return fecha


def e(t):
    return html.escape(str(t), quote=True)


def una_novedad(m):
    """El <li> de la lista de novedades, con la misma forma que los que ya están."""
    puntos = ''.join(
        '<li><b>%s</b> %s</li>' % (e(x.get('titulo', '')), e(x.get('texto', '')))
        for x in m.get('novedades', [])[:6])
    return ('<li class="ultima" data-app="compu"><div class="vn">'
            '<span class="ver">%s</span><span class="app compu">Compu</span>'
            '<time datetime="%s">%s</time></div>'
            '<div class="min0"><h3>%s</h3><p>%s</p><ul>%s</ul></div></li>'
            % (e(m['completa']), e(m['fecha']), e(en_castellano(m['fecha'])),
               e(m.get('titulo', 'Cosas nuevas')),
               e((m.get('novedades') or [{}])[0].get('texto', '')[:240]),
               puntos))


def partir_en_items(cuerpo):
    """Los <li> de primer nivel de la lista, enteros.

    A ojo esto es un re.findall de una línea, y por eso lo hice así la primera vez y rompí la
    página: cada novedad tiene adentro su propia lista de puntos, también con <li>, así que
    cualquier «hasta el primer </li>» corta por la mitad y se pierden items. Se vieron 174 donde
    había 126.

    Los de primer nivel se reconocen sin ambigüedad: son los únicos que llevan data-app. Así que
    se buscan esos comienzos y cada item va de un comienzo al siguiente. Sin adivinar dónde
    termina nada.
    """
    arranques = [m.start() for m in re.finditer(r'<li[^>]*\sdata-app="', cuerpo)]
    if not arranques:
        return []
    cortes = arranques + [len(cuerpo)]
    return [cuerpo[cortes[i]:cortes[i + 1]].strip() for i in range(len(arranques))]


def ordenar_la_lista(s):
    """La lista de novedades, de la más nueva a la más vieja, con una sola «ultima»."""
    marca = '<ol class="vlista" id="vlista">'
    ini = s.index(marca) + len(marca)
    fin = s.index('</ol>', ini)
    items = partir_en_items(s[ini:fin])
    if not items:
        return s

    def clave(it):
        f = re.search(r'datetime="([\d-]+)"', it)
        v = re.search(r'<span class="ver">([\d.]+)</span>', it)
        nn = [int(x) for x in v.group(1).split('.')] if v else [0]
        return (f.group(1) if f else '0000-00-00', nn + [0] * (3 - len(nn)))

    items = [re.sub(r'^<li class="ultima" ', '<li ', x) for x in items]
    # Sin repetidos: publicar dos veces el mismo número pasa, y la misma versión dos veces en la
    # lista se nota. Se queda la primera, que es la que acaba de entrar.
    vistas, unicos = set(), []
    for x in items:
        v = re.search(r'<span class="ver">([\d.]+)</span>', x)
        k = (v.group(1) if v else None, re.search(r'data-app="(\w+)"', x).group(1))
        if v and k in vistas:
            continue
        vistas.add(k)
        unicos.append(x)
    items = unicos
    items.sort(key=clave, reverse=True)
    items[0] = items[0].replace('<li ', '<li class="ultima" ', 1)
    # Y una red: si al rearmar se perdió aunque sea un item, se deja todo como estaba. Perder
    # novedades sin que nadie se entere es peor que tenerlas desordenadas.
    nuevo = s[:ini] + '\n          ' + '\n          '.join(items) + '\n        ' + s[fin:]
    # La red: contar los <li> de primer nivel antes y después. Si no coinciden (salvo por los
    # repetidos que se sacaron a propósito), algo se perdió al rearmar y se deja todo como estaba.
    # Perder novedades sin que nadie se entere es peor que tenerlas desordenadas: ya me pasó, con
    # un corte por regex que veía 174 items donde había 126.
    if len(partir_en_items(nuevo[ini:nuevo.index('</ol>', ini)])) != len(items):
        return s
    if nuevo.count('</li>') > s.count('</li>'):
        return s
    return nuevo


def al_dia(sitio):
    m = el_aviso(sitio)
    if not m:
        print('  (no hay aviso de la nueva: no toco el sitio)')
        return False
    p = os.path.join(sitio, 'index.html')
    s = open(p, encoding='utf-8').read()
    antes = s
    ver = m['completa']

    # 1) la ficha para los buscadores
    s = re.sub(r'"softwareVersion":"[\d.]+"', '"softwareVersion":"%s"' % ver, s, count=1)

    # 2) el cartelito de «Nuevo» de arriba de todo
    s = re.sub(r'(<a class="ultimo" href="#actualizaciones"><b>Nuevo</b><span>)[^<]*(</span></a>)',
               lambda x: x.group(1) + e(m.get('titulo', 'Hay cosas nuevas')) + ' · compu ' + e(ver) + x.group(2),
               s, count=1)

    # 3) la lista de novedades: la nueva arriba de todo. Los repetidos y el orden los resuelve
    #    ordenar_la_lista, que es la única que sabe cortar bien los items.
    marca = '<ol class="vlista" id="vlista">'
    i = s.find(marca)
    if i < 0:
        sys.exit('al_dia_el_sitio: no encuentro la lista de novedades')
    i += len(marca)
    s = s[:i] + '\n          ' + una_novedad(m) + s[i:]

    # 4) ordenada por fecha, sin repetidos, con una sola marcada como la última.
    s = ordenar_la_lista(s)

    if s == antes:
        print('  el sitio ya estaba al día')
        return False
    open(p, 'w', encoding='utf-8').write(s)
    print('  sitio al día: %s · %s' % (ver, m.get('titulo', '')))
    return True


if __name__ == '__main__':
    sitio = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..')
    al_dia(os.path.abspath(sitio))
