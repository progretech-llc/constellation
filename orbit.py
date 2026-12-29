"""Constellation's self-contained investigation UI, separate from source snapshots."""
from pathlib import Path

from flask import Response, jsonify, request, send_from_directory

BASE = Path(__file__).resolve().parent
VERSION = (BASE / 'VERSION').read_text(encoding='ascii').strip()
ASSETS = {
    'site.css', 'orbit.js', 'ledger.js', 'copy.js', 'control.js', 'vault.js', 'fixture.js',
    'transfer.js', 'handoff.js',
}
SHELL = {'/offline', '/register-sw.js', '/manifest.webmanifest', '/icon.svg',
         *('/orbit/' + name for name in ASSETS)}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
       "connect-src 'self'; manifest-src 'self'; worker-src 'self'; "
       "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")


def investigation():
    return send_from_directory(BASE, 'offline.html')


def navigation():
    """Leave the Bokeh report and its embedded tools intact."""
    tags = (BASE / 'orbit' / 'map-head.html').read_text(encoding='utf-8')
    links = ('<nav id="map-tools" aria-label="Map navigation">'
             '<a href="/offline">Activity workspace</a>'
             '<a href="/settings">Data settings</a>'
             '<span id="map-freshness">Selected snapshot</span></nav>')
    return tags, links


def register(app, private):
    app.add_url_rule('/offline', 'investigation', investigation)

    @app.get('/orbit/<name>')
    def orbit_asset(name):
        if name not in ASSETS:
            return '', 404
        return send_from_directory(BASE / 'orbit', name)

    @app.get('/manifest.webmanifest')
    def manifest():
        response = jsonify({
            'name': 'Constellation by ProgreTech', 'short_name': 'Constellation',
            'description': 'Explore recorded agent and project activity on this device.',
            'id': '/', 'start_url': '/offline', 'scope': '/', 'display': 'standalone',
            'background_color': '#091626', 'theme_color': '#102138',
            'icons': [{'src': '/icon.svg', 'sizes': 'any', 'type': 'image/svg+xml'}],
        })
        response.mimetype = 'application/manifest+json'
        return response

    @app.get('/sw.js')
    def sw():
        # The signed script has no native map storage or fallback path.
        parts = ['sw-private.js'] if private() else ['sw.js', 'orbit/local-map.js']
        parts.append('orbit/worker-core.js')
        script = '\n'.join((BASE / path).read_text(encoding='utf-8') for path in parts)
        return Response(script, mimetype='text/javascript')

    @app.get('/register-sw.js')
    def register_sw():
        return send_from_directory(BASE / 'orbit', 'entry.js', mimetype='text/javascript')

    @app.get('/icon.svg')
    def icon():
        return send_from_directory(BASE, 'icon.svg', mimetype='image/svg+xml')

    @app.after_request
    def boundaries(response):
        response.headers['X-Constellation-Version'] = VERSION
        response.headers['X-Content-Type-Options'] = 'nosniff'
        path = request.path
        # Chromium otherwise posts a null Origin from this form. Preserve CSRF,
        # reject foreign origins and send no referrer across origin boundaries.
        response.headers['Referrer-Policy'] = 'same-origin' if path == '/settings' else 'no-referrer'
        # No dynamic source, credentials or principal data in these resources.
        if response.status_code == 200 and path in SHELL:
            response.headers['Cache-Control'] = 'private, no-cache' if private() else 'public, no-cache'
            response.headers['X-Constellation-Asset'] = 'orbit-v3'
        else:
            response.headers['Cache-Control'] = 'no-cache' if path == '/sw.js' else 'no-store'
        if path in SHELL or (path == '/' and response.headers.get('X-Constellation-View') == 'investigation'):
            response.headers['Content-Security-Policy'] = CSP
        return response
