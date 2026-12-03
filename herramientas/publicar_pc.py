#!/usr/bin/env python3
"""Publica una versión de FRIDAY para la compu (Windows, Linux y Mac) en la página de BufaLabs.

Para cada sistema arma su aviso firmado (actualizaciones/friday.json para Windows,
actualizaciones/friday-linux.json para Linux) y copia a actualizaciones/v<versión>/ solo los archivos
que cambiaron (los que quedaron igual apuntan a la versión donde ya estaban). También rehace las
descargas completas (descargas/FRIDAY-Setup.exe, descargas/FRIDAY.zip y descargas/FRIDAY-linux.tar.gz).
Antes, compilá todo con codigo-exe/compilar.sh (FRIDAY.exe, friday de Linux y FRIDAY-Setup.exe).

Uso: python3 publicar_pc.py <carpeta de FRIDAY> <repo de la página> <archivo con la clave privada> [windows,linux,mac]
La carpeta de FRIDAY tiene friday.html, FRIDAY.exe, codigo-exe/ y linux/ (friday, friday.png, instalar.sh, LEEME.txt).
En Windows también va la isla (FRIDAY-Isla-<versión>.exe, la más nueva que haya en la carpeta de FRIDAY).
Para la Mac: mac/ con friday-mac (universal), main.go (de ahí sale la versión del programa) y FRIDAY-mac.zip
(los arma build_mac.py, con este mismo friday.html adentro de FRIDAY.app).
"""
import base64, datetime, hashlib, io, json, os, re, shutil, sys, tarfile, zipfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

SISTEMAS = {
    'windows': {
        'manifiesto': 'friday.json', 'exe': 'FRIDAY.exe',
        # nombre publicado -> dónde está, relativo a la carpeta de FRIDAY
        'archivos': {'friday.html': 'friday.html', 'FRIDAY.exe': 'FRIDAY.exe', 'bufalabs.ico': 'bufalabs.ico', 'friday.ico': 'friday.ico',
                     'INSTALAR-FRIDAY.bat': 'INSTALAR-FRIDAY.bat', 'instalar-voz.bat': 'instalar-voz.bat',
                     'presentacion-friday.html': 'presentacion-friday.html', 'LEEME-EXE.txt': 'LEEME-EXE.txt'},
        'descarga': ['FRIDAY.exe', 'friday.html', 'bufalabs.ico', 'friday.ico', 'INSTALAR-FRIDAY.bat', 'instalar-voz.bat'],
    },
    'linux': {
        'manifiesto': 'friday-linux.json', 'exe': 'friday', 'version_de': 'linux/main.go',
        'archivos': {'friday.html': 'friday.html', 'friday': 'linux/friday', 'friday-isla': 'linux/friday-isla', 'friday-ventana': 'linux/friday-ventana', 'friday.png': 'linux/friday.png', 'instalar.sh': 'linux/instalar.sh'},
        'descarga': ['friday', 'friday-isla', 'friday-ventana', 'friday.html', 'friday.png', 'instalar.sh'],
    },
    'mac': {
        'manifiesto': 'friday-mac.json', 'exe': 'friday-mac', 'version_de': 'mac/main.go',
        'archivos': {'friday.html': 'friday.html', 'friday-mac': 'mac/friday-mac'},
        'descarga': [],
    },
}


def huella(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def tup(v):
    return tuple(int(x) for x in str(v).split('.'))


def isla_mas_nueva(fri):
    """FRIDAY-Isla-<versión>.exe (la isla de arriba de la pantalla): la más nueva que haya en la carpeta.
    Forma vieja, de cuando cada isla tenía su propio nombre. Hoy se llama siempre igual."""
    mejor = None
    for n in os.listdir(fri):
        m = re.fullmatch(r'FRIDAY-Isla-([\d.]+)\.exe', n)
        if m and (mejor is None or tup(m.group(1)) > tup(mejor[1])):
            mejor = (n, m.group(1))
    return mejor and mejor[0]


def isla_al_dia(fri, sitio):
    """La isla se llama siempre FRIDAY-Isla.exe (así se reemplaza a sí misma sin dejar tres abiertas).

    Eso dejaba tres pasos a mano en cada versión —copiarla a descargas/, cambiarle la huella al
    instalador y rehacer isla.json— y los tres fallan calladitos: si te olvidás de isla.json la
    barra nunca se entera de que hay una nueva, y si te olvidás de la huella el instalador se
    niega a instalarla. Ahora los hace el publicador, y la versión sale de lo que la página pide
    (ISLA_QUIERO), así no pueden quedar en desacuerdo.
    """
    exe = os.path.join(fri, 'FRIDAY-Isla.exe')
    if not os.path.exists(exe):
        return None
    html = open(os.path.join(fri, 'friday.html'), encoding='utf-8').read()
    m = re.search(r"const ISLA_QUIERO='([\d.]+)'", html)
    if not m:
        sys.exit('friday.html no dice qué isla quiere (ISLA_QUIERO)')
    ver, h = m.group(1), huella(exe)

    # la huella en el instalador (va en mayúsculas, que es como la escribe PowerShell)
    rbat = os.path.join(fri, 'INSTALAR-FRIDAY.bat')
    bat = open(rbat, encoding='latin-1').read()
    cuantas = len(re.findall(r"\$h='[0-9A-Fa-f]{64}'", bat))
    if not cuantas:
        sys.exit('INSTALAR-FRIDAY.bat no tiene ninguna huella de la isla')
    nuevo = re.sub(r"(\$h=')[0-9A-Fa-f]{64}(')", lambda g: g.group(1) + h.upper() + g.group(2), bat)
    if nuevo != bat:
        open(rbat, 'w', encoding='latin-1').write(nuevo)
        print(f'  INSTALAR-FRIDAY.bat: huella de la isla al día (en {cuantas} lugares)')
    assert h.upper() in open(rbat, encoding='latin-1').read(), 'no quedó la huella en el instalador'

    shutil.copy2(exe, os.path.join(sitio, 'descargas', 'FRIDAY-Isla.exe'))
    ri = os.path.join(sitio, 'actualizaciones', 'isla.json')
    antes = json.load(open(ri)) if os.path.exists(ri) else {}
    if antes.get('version') and tup(antes['version']) > tup(ver):
        sys.exit(f"isla: la publicada ({antes['version']}) es más nueva que esta ({ver})")
    if antes.get('version') == ver and antes.get('sha256') != h:
        sys.exit(f'isla: cambió el programa pero sigue diciendo {ver}: subí la versión')
    json.dump({'version': ver, 'url': 'https://bufalabs-arg.github.io/descargas/FRIDAY-Isla.exe', 'sha256': h},
              open(ri, 'w'), indent=1)
    print(f'  isla {ver} ({h[:12]}…) → descargas/ y actualizaciones/isla.json')
    return 'FRIDAY-Isla.exe'


def publicar(sis, fri, sitio, firmar, ver, grande, exe, nov, ya):
    cfg = SISTEMAS[sis]
    if sis == 'windows' and isla_al_dia(fri, sitio):
        # La isla NO va en el manifiesto: FRIDAY.exe 3.20 rechaza las actualizaciones con archivos que no conoce.
        # Va en FRIDAY.zip y suelta en descargas/; la instala INSTALAR-FRIDAY.bat (que sí se actualiza y tiene su huella).
        cfg = dict(cfg, descarga=cfg['descarga'] + ['FRIDAY-Isla.exe'])
    elif sis == 'windows' and isla_mas_nueva(fri):
        n = isla_mas_nueva(fri)
        cfg = dict(cfg, descarga=cfg['descarga'] + [n])
        shutil.copy2(os.path.join(fri, n), os.path.join(sitio, 'descargas', n))
        bat = open(os.path.join(fri, 'INSTALAR-FRIDAY.bat'), encoding='latin-1').read()
        assert huella(os.path.join(fri, n)).upper() in bat, 'INSTALAR-FRIDAY.bat no tiene la huella de ' + n
    act = os.path.join(sitio, 'actualizaciones')
    prev = os.path.join(act, cfg['manifiesto'])
    if os.path.exists(prev):
        viejo = json.loads(base64.b64decode(json.load(open(prev))['datos']))
        ant = {a['nombre']: a['sha256'] for a in viejo['archivos']}
        h_exe = huella(os.path.join(fri, cfg['archivos'][cfg['exe']]))
        if ant.get(cfg['exe']) and ant[cfg['exe']] != h_exe and viejo['exe'] == exe:
            sys.exit(f"{cfg['exe']} cambió pero sigue diciendo {exe}: subí appVersion")
        if tup(viejo.get('completa') or viejo['version']) > tup(ver):
            sys.exit(f'{sis}: esa versión es más vieja que la publicada')

    archivos, nuevos = [], 0
    for n, rel_src in cfg['archivos'].items():
        p = os.path.join(fri, rel_src)
        if not os.path.exists(p):
            if n == cfg['exe']:
                sys.exit(f'falta {p}')
            continue
        h = huella(p)
        rel = ya.get((n, h))
        if not rel:
            rel = f'v{ver}/{n}'
            os.makedirs(os.path.join(act, f'v{ver}'), exist_ok=True)
            shutil.copy2(p, os.path.join(act, rel))
            ya[(n, h)] = rel
            nuevos += 1
        archivos.append({'nombre': n, 'url': rel, 'sha256': h, 'bytes': os.path.getsize(p)})

    datos = {'producto': 'FRIDAY PC', 'sistema': sis, 'version': grande, 'completa': ver, 'exe': exe,
             'fecha': datetime.date.today().isoformat(), 'titulo': nov.get('titulo', ''), 'novedades': nov.get('items', []), 'archivos': archivos}
    b = json.dumps(datos, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    with open(prev, 'w') as f:
        json.dump({'datos': base64.b64encode(b).decode(), 'firma': base64.b64encode(firmar(b)).decode()}, f, indent=1)

    # la descarga completa, para instalarla de cero
    desc = os.path.join(sitio, 'descargas')
    os.makedirs(desc, exist_ok=True)
    if sis == 'mac':
        zp = os.path.join(fri, 'mac', 'FRIDAY-mac.zip')
        with zipfile.ZipFile(zp) as z:
            adentro = hashlib.sha256(z.read('FRIDAY.app/Contents/Resources/friday.html')).hexdigest()
            prog = hashlib.sha256(z.read('FRIDAY.app/Contents/MacOS/friday')).hexdigest()
        if adentro != huella(os.path.join(fri, 'friday.html')) or prog != huella(os.path.join(fri, 'mac', 'friday-mac')):
            sys.exit('FRIDAY-mac.zip lleva otro friday.html u otro programa: rearmalo con build_mac.py')
        shutil.copy2(zp, os.path.join(desc, 'FRIDAY-mac.zip'))
        print(f'mac: FRIDAY-mac.zip ({os.path.getsize(zp) // 1048576} MB) en descargas.')
    elif sis == 'windows':
        leeme = os.path.join(desc, 'LEEME.txt')
        zp = os.path.join(desc, 'FRIDAY.zip')
        with zipfile.ZipFile(zp + '.nuevo', 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            z.writestr(zipfile.ZipInfo('FRIDAY/'), '')
            if os.path.exists(leeme):
                z.write(leeme, 'FRIDAY/LEEME.txt')
            for n in cfg['descarga']:
                p = os.path.join(fri, cfg['archivos'].get(n, n))
                if os.path.exists(p):
                    z.write(p, 'FRIDAY/' + n)
        os.replace(zp + '.nuevo', zp)
        # el instalador de un solo archivo (FRIDAY-Setup.exe), si está compilado con esta misma versión
        setup = os.path.join(fri, 'FRIDAY-Setup.exe')
        carga = os.path.join(fri, 'codigo-exe', 'setup', 'payload.zip')
        if os.path.exists(setup):
            with zipfile.ZipFile(carga) as z:
                adentro = re.search(r"const FRIDAY_VER\s*=\s*'([\d.]+)'", z.read('friday.html').decode('utf-8')).group(1)
                h_exe = hashlib.sha256(z.read('FRIDAY.exe')).hexdigest()
            if adentro != ver or h_exe != huella(os.path.join(fri, 'FRIDAY.exe')):
                sys.exit(f'FRIDAY-Setup.exe lleva la {adentro} (u otro FRIDAY.exe): recompilalo con compilar.sh')
            if os.path.getmtime(setup) < os.path.getmtime(carga):
                sys.exit('FRIDAY-Setup.exe es más viejo que su payload.zip: recompilalo con compilar.sh')
            shutil.copy2(setup, os.path.join(desc, 'FRIDAY-Setup.exe'))
            print(f'windows: FRIDAY-Setup.exe ({os.path.getsize(setup) // 1048576} MB) en descargas.')
    else:
        tp = os.path.join(desc, 'FRIDAY-linux.tar.gz')
        with tarfile.open(tp + '.nuevo', 'w:gz', compresslevel=9) as t:
            def meter(src, nombre, modo):
                ti = t.gettarinfo(src, 'FRIDAY/' + nombre)
                ti.mode, ti.uid, ti.gid, ti.uname, ti.gname = modo, 0, 0, '', ''
                with open(src, 'rb') as f:
                    t.addfile(ti, f)
            d = tarfile.TarInfo('FRIDAY')
            d.type, d.mode, d.mtime = tarfile.DIRTYPE, 0o755, int(datetime.datetime.now().timestamp())
            t.addfile(d)
            for n in cfg['descarga']:
                meter(os.path.join(fri, cfg['archivos'][n]), n, 0o755 if n in ('friday', 'instalar.sh') else 0o644)
            leeme = os.path.join(fri, 'linux', 'LEEME.txt')
            if os.path.exists(leeme):
                meter(leeme, 'LEEME.txt', 0o644)
        os.replace(tp + '.nuevo', tp)
    print(f'{sis}: publicada la {ver} ({cfg["exe"]} {exe}): {len(archivos)} archivos, {nuevos} nuevos.')


def nueva_al_dia(sitio, firmar, ver_pagina, nov, codigo=None):
    """El aviso de actualización de la FRIDAY nueva (la de un solo archivo).

    La nueva es otro producto que la vieja de Windows: un solo .exe con la página adentro, sin
    friday.html al costado ni .bat. Por eso tiene su propio aviso y su propio nombre de sistema,
    «windows-nueva», y no «windows». Eso último es un cinturón de seguridad, no un detalle: el
    aviso de la vieja lista el FRIDAY.exe 3.20 —cuyo código se perdió— y si la nueva lo aceptara
    se instalaría la vieja encima de sí misma.

    Lleva los dos archivos, y ahí está lo bueno: la página pesa 1,5 MB y el programa 10, así que
    los arreglos de la página (que son casi todos) llegan solos sin bajar el programa de nuevo.
    """
    codigo = codigo or os.path.join(os.path.dirname(__file__), '..', '..', 'work', 'pcnueva')
    exe = os.path.join(sitio, 'descargas', 'FRIDAY-nueva.exe')
    main_go = os.path.join(codigo, 'main.go')
    if not (os.path.exists(exe) and os.path.exists(main_go)):
        return None
    vexe = re.search(r'appVersion\s*=\s*"([\d.]+)"', open(main_go, encoding='utf-8').read()).group(1)
    act = os.path.join(sitio, 'actualizaciones')
    ri = os.path.join(act, 'friday-nueva.json')
    if os.path.exists(ri):
        viejo = json.loads(base64.b64decode(json.load(open(ri))['datos']))
        if tup(viejo['exe']) > tup(vexe):
            sys.exit(f"nueva: la publicada ({viejo['exe']}) es más nueva que esta ({vexe})")
        hv = {a['nombre']: a['sha256'] for a in viejo['archivos']}
        if viejo['exe'] == vexe and hv.get('FRIDAY-nueva.exe') != huella(exe):
            sys.exit(f'nueva: cambió el programa pero sigue diciendo {vexe}: subí appVersion')

    # La ventana propia: la compila la maquina de Windows del repo privado y queda ahi. Si esta,
    # viaja con la actualizacion y se instala al lado del programa; si no esta, no pasa nada, porque
    # FRIDAY sigue abriendose en el navegador como siempre.
    vent = os.path.join(sitio, 'descargas', 'friday-ventana.exe')
    partes = [('FRIDAY-nueva.exe', exe, f'nueva{vexe}'),
              ('friday.html', os.path.join(sitio, '..', 'work', 'pc105', 'FRIDAY', 'friday.html'), f'v{ver_pagina}')]
    if os.path.exists(vent):
        partes.append(('friday-ventana.exe', vent, 'ventana-' + huella(vent)[:8]))

    archivos = []
    for nombre, origen, carpeta in partes:
        if not os.path.exists(origen):
            sys.exit('nueva: no encuentro ' + origen)
        h = huella(origen)
        rel = f'{carpeta}/{nombre}'
        destino = os.path.join(act, rel)
        if not os.path.exists(destino) or huella(destino) != h:
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            shutil.copy2(origen, destino)
        archivos.append({'nombre': nombre, 'url': rel, 'sha256': h, 'bytes': os.path.getsize(origen)})

    datos = {'producto': 'FRIDAY (un solo archivo)', 'sistema': 'windows-nueva',
             'version': ver_pagina.split('.')[0], 'completa': ver_pagina, 'exe': vexe,
             'fecha': datetime.date.today().isoformat(), 'titulo': nov.get('titulo', ''),
             'novedades': nov.get('items', []), 'archivos': archivos}
    b = json.dumps(datos, ensure_ascii=False).encode()
    with open(ri, 'w') as f:
        json.dump({'datos': base64.b64encode(b).decode(), 'firma': base64.b64encode(firmar(b)).decode()}, f, indent=1)
    print(f'  nueva {vexe} + página {ver_pagina} → actualizaciones/friday-nueva.json')
    return 'friday-nueva.json'


def main(fri, sitio, clave, sistemas='windows,linux'):
    html = open(os.path.join(fri, 'friday.html'), encoding='utf-8').read()
    ver = re.search(r"const FRIDAY_VER\s*=\s*'(\d+(?:\.\d+)?)'", html).group(1)   # "101.02"
    grande = ver.split('.')[0]                                                    # "101" (lo que entienden las FRIDAY viejas)
    nov = json.loads(re.search(r'const NOVEDADES=(\{.*?\});\n', html).group(1))
    assert nov['version'] == ver, 'NOVEDADES no es de esta versión'
    def exe_de(sis):
        return re.search(r'appVersion\s*=\s*"([\d.]+)"', open(os.path.join(fri, SISTEMAS[sis].get('version_de', 'codigo-exe/main.go'))).read()).group(1)
    act = os.path.join(sitio, 'actualizaciones')
    os.makedirs(act, exist_ok=True)
    k = Ed25519PrivateKey.from_private_bytes(base64.b64decode(open(clave).read().strip()))
    # lo que ya estaba publicado: (nombre, huella) -> dónde está
    ya = {}
    for d in sorted(os.listdir(act)):
        if d.startswith('v') and os.path.isdir(os.path.join(act, d)):
            for n in os.listdir(os.path.join(act, d)):
                ya.setdefault((n, huella(os.path.join(act, d, n))), f'{d}/{n}')
    for sis in sistemas.split(','):
        publicar(sis.strip(), fri, sitio, k.sign, ver, grande, exe_de(sis.strip()), nov, ya)
    if 'windows' in sistemas:
        nueva_al_dia(sitio, k.sign, ver, nov)


if __name__ == '__main__':
    main(*sys.argv[1:5])
