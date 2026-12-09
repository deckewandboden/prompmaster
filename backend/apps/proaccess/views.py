import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse, HttpResponseNotFound
from django.middleware.csrf import get_token
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.clickjacking import xframe_options_sameorigin

from apps.devices.services import register_device, validate_device_token
from .assets import GoldenMasterIntegrityError, read_verified_asset
from .forms import DeviceRegistrationForm
from .services import active_product_assignment, assignment_expiry_context, has_internal_staff_access, DEVICE_COOKIE, LEGACY_DEVICE_COOKIE

logger = logging.getLogger(__name__)

V2_ASSET_REV = b'20261023-review-l10n2'
V2_STYLE = b'<link rel="stylesheet" href="/static/css/promptfinisher_v2.20260922.css?v=' + V2_ASSET_REV + b'">'
V2_SCRIPT = b'<script src="/static/js/promptfinisher_ui_v2.20260922.js?v=' + V2_ASSET_REV + b'" defer></script>'
I18N_SCRIPT = b'<script src="/static/js/promptfinisher_product_i18n.20261011.js?v=' + V2_ASSET_REV + b'" defer></script>'
# Cache-bust only the changed Pro presentation assets. Free, i18n, legacy
# Golden Masters and their revisioned URLs keep their existing contract.
V2_PRO_ASSET_REV = b'20261113-pro-prepaint-header1'
V2_PRO_STYLE = b'<link rel="stylesheet" href="/static/css/promptfinisher_v2.20260922.css?v=' + V2_PRO_ASSET_REV + b'">'
V2_PRO_SCRIPT = b'<script src="/static/js/promptfinisher_ui_v2.20260922.js?v=' + V2_PRO_ASSET_REV + b'" defer></script>'
# The Pro source is a validated legacy Golden Master. Keep it fully invisible
# before deferred JS replaces its layout, rather than briefly painting it.
# Recovery on window.load reveals the legacy UI if the V2 script fails to run;
# JS-disabled visitors also receive a visible fallback.
V2_PREPAINT_GUARD = (
    b'<style id="pmv2-prepaint-guard">body{opacity:0!important}</style>'
    b'<noscript><style>body{opacity:1!important}</style></noscript>'
    b'<script>window.addEventListener("load",function(){'
    b'var guard=document.getElementById("pmv2-prepaint-guard");'
    b'if(guard)guard.remove();'
    b'},{once:true});</script>'
)


def _inject_v2_ui(data: bytes, *, language_cookie: str = 'de', prepaint_guard: bool = False) -> bytes:
    head_marker = b'</head>'
    body_marker = b'</body></html>'

    # The preserved Golden Masters still reference the historic remote netstyle
    # logo in the header that V2 removes immediately after DOM startup. Avoid
    # opening an unnecessary external connection on redesigned routes. Legacy
    # routes continue to serve the original bytes unchanged.
    remote_logo = (
        b'https://netstyle.de/public_pictures/'
        b'netstyle%20Logo%20OHNE%20Netz%20FREIGESTELLT.png'
    )
    transparent_pixel = (
        b'data:image/gif;base64,'
        b'R0lGODlhAQABAAAAACw='
    )
    data = data.replace(remote_logo, transparent_pixel)
    if data.count(head_marker) != 1 or data.count(body_marker) != 1:
        raise GoldenMasterIntegrityError('PROMPTFINISHER V2 injection markers are not unique.')

    # The immutable Golden Masters deliberately start in German.  The V2
    # translation script switches <html lang> in the browser, but a raw HTTP
    # response (and crawlers or assistive clients before JS executes) must also
    # advertise the selected cookie language.  Do not change the legacy routes
    # or the asset files, and never reflect arbitrary cookie bytes into HTML.
    html_tag = b'<html lang="de">'
    if data.count(html_tag) != 1:
        raise GoldenMasterIntegrityError('PROMPTFINISHER V2 HTML language marker is not unique.')
    language = (language_cookie or 'de').lower()
    allowed = {code for code, _label in settings.LANGUAGES}
    if language not in allowed:
        language = 'de'
    data = data.replace(html_tag, b'<html lang="' + language.encode('ascii') + b'">', 1)
    head_assets = (V2_PRO_STYLE if prepaint_guard else V2_STYLE)
    if prepaint_guard:
        head_assets += V2_PREPAINT_GUARD
    script = V2_PRO_SCRIPT if prepaint_guard else V2_SCRIPT
    data = data.replace(head_marker, head_assets + head_marker, 1)
    data = data.replace(body_marker, script + I18N_SCRIPT + body_marker, 1)
    return data


def _inject_cookie_notice(data: bytes) -> bytes:
    """Apply first-party privacy chrome to both current and rollback routes.
    The verified source assets on disk remain unchanged.
    """
    for old, new in (
        (b'https://netstyle.de/public_pictures/netstyle%20Logo%20OHNE%20Netz%20FREIGESTELLT.png',
         b'/static/brand/promptfinisher-logo-hq.png'),
        (b'https://www.netstyle.de/impressum/', b'/legal/imprint/'),
        (b'https://www.netstyle.de/datenschutzerklaerung/', b'/legal/privacy/'),
        (b'https://www.netstyle.de/cookie-richtlinie-eu/', b'/legal/privacy/'),
    ):
        data = data.replace(old, new)
    data = data.replace(b'</head>', b'<link rel="stylesheet" href="/static/css/pf_cookie_notice.20261201.css"></head>', 1)
    data = data.replace(b'</body></html>', b'<script defer src="/static/js/pf_cookie_notice.20261201.js"></script></body></html>', 1)
    return data


def _remove_v2_source_status(data: bytes) -> bytes:
    """Hide internal prompt-source indicators on current Free/Pro V2.

    The verified legacy assets stay byte-identical on disk and on the permanent
    rollback routes. Free no longer writes to its source-status node, so that
    node can be removed. Pro's server runtime still updates #charInfo as part
    of its normal state machine; keep an inert hidden node in V2 so the bridge
    never dereferences a missing element while no provenance text is visible.
    """
    free_node = b'<span class="copy-state" id="copyState"></span>'
    pro_node = b'<span class="char-info" id="charInfo"></span>'
    pro_hidden_node = (
        b'<span class="char-info" id="charInfo" hidden aria-hidden="true"></span>'
    )
    data = data.replace(free_node, b'', 1)
    data = data.replace(pro_node, pro_hidden_node, 1)
    return data



def _device_cookie(request):
    return request.COOKIES.get(DEVICE_COOKIE) or request.COOKIES.get(LEGACY_DEVICE_COOKIE, '')


def _set_device_cookie(response, raw):
    response.set_cookie(
        DEVICE_COOKIE, raw, max_age=400 * 24 * 60 * 60,
        secure=settings.SESSION_COOKIE_SECURE, httponly=True,
        samesite='Lax', path='/',
    )
    response.delete_cookie(LEGACY_DEVICE_COOKIE, path='/pro/', samesite='Lax')
    return response


def _user_agent_families(request):
    ua = request.META.get('HTTP_USER_AGENT', '')[:500].lower()
    if 'windows' in ua:
        os_family = 'Windows'
    elif 'android' in ua:
        os_family = 'Android'
    elif 'iphone' in ua or 'ipad' in ua:
        os_family = 'iOS/iPadOS'
    elif 'mac os' in ua or 'macintosh' in ua:
        os_family = 'macOS'
    elif 'linux' in ua:
        os_family = 'Linux'
    else:
        os_family = 'Unbekannt'

    if 'edg/' in ua:
        browser = 'Edge'
    elif 'firefox/' in ua:
        browser = 'Firefox'
    elif 'chrome/' in ua or 'crios/' in ua:
        browser = 'Chrome'
    elif 'safari/' in ua:
        browser = 'Safari'
    else:
        browser = 'Browser'
    return os_family, browser


def _access(request):
    assignment = active_product_assignment(request.user, 'PRO')
    if not assignment:
        return None, None
    token = _device_cookie(request)
    device = validate_device_token(request.user, token, product_code='PRO')
    if device and device.license_id != assignment.license_id:
        # License reassignment should already revoke the old credential. Treat
        # any remaining mismatch conservatively and require registration again.
        device = None
    return assignment, device


@login_required
def launch(request):
    if has_internal_staff_access(request.user):
        return redirect('proaccess:content')
    assignment, device = _access(request)
    if not assignment:
        messages.error(request, 'Für dieses Benutzerkonto ist keine aktive PROMPTFINISHER-Pro-Lizenz zugewiesen.')
        return redirect('portal:licenses')
    if not device:
        return redirect('proaccess:register_device')
    expiry = assignment_expiry_context(assignment)
    if expiry and expiry['level'] == 'critical':
        ack_key = f"{assignment.license_id}:{expiry['valid_until'].isoformat()}"
        if request.session.get('pro_critical_warning_ack') != ack_key:
            return redirect('proaccess:renewal_warning')
    return redirect('proaccess:content')


@login_required
def register_device_view(request):
    if has_internal_staff_access(request.user):
        return redirect('proaccess:content')
    assignment = active_product_assignment(request.user, 'PRO')
    if not assignment:
        raise PermissionDenied
    current = validate_device_token(request.user, _device_cookie(request), product_code='PRO')
    if current and current.license_id == assignment.license_id:
        return redirect('proaccess:content')

    os_family, browser_family = _user_agent_families(request)
    suggested = f'{os_family} · {browser_family}'
    form = DeviceRegistrationForm(request.POST or None, initial={'display_name': suggested})
    if request.method == 'POST' and form.is_valid():
        try:
            _device, raw = register_device(
                request.user,
                assignment.license,
                form.cleaned_data['display_name'],
                os_family=os_family,
                browser_family=browser_family,
            )
        except ValidationError as exc:
            form.add_error(None, exc.messages[0])
        else:
            response = redirect('proaccess:content')
            return _set_device_cookie(response, raw)
    return render(
        request,
        'proaccess/register_device.html',
        {'form': form, 'license': assignment.license, 'device_limit': assignment.license.product.default_device_limit},
    )


@login_required
def renewal_warning(request):
    if has_internal_staff_access(request.user):
        return redirect('proaccess:content')
    assignment, device = _access(request)
    if not assignment:
        return redirect('portal:licenses')
    if not device:
        return redirect('proaccess:register_device')
    expiry = assignment_expiry_context(assignment)
    if not expiry or expiry['level'] != 'critical':
        return redirect('proaccess:content')
    ack_key = f"{assignment.license_id}:{expiry['valid_until'].isoformat()}"
    if request.method == 'POST':
        request.session['pro_critical_warning_ack'] = ack_key
        return redirect('proaccess:content')
    return render(
        request,
        'proaccess/renewal_warning.html',
        {'assignment': assignment, 'expiry': expiry},
    )


def _pro_runtime_response(request, *, ui_v2=False):
    internal_staff = has_internal_staff_access(request.user)
    assignment, device = (None, None) if internal_staff else _access(request)
    if not internal_staff and not assignment:
        raise PermissionDenied
    if not internal_staff and not device:
        return redirect('proaccess:register_device')

    # Serve the deterministic runtime derivative. The exact Golden Master stays
    # immutable as the regression reference; the runtime bridge routes actual
    # composition/ratings to the versioned server domain.
    try:
        data = read_verified_asset(settings.PRO_RUNTIME_PATH, settings.PRO_RUNTIME_SHA256)
    except GoldenMasterIntegrityError:
        logger.exception('PROMPTFINISHER Pro runtime asset failed integrity validation')
        return render(request, 'proaccess/asset_missing.html', status=503)
    csrf_token = get_token(request)
    marker = b'__PM_CSRF_TOKEN__'
    if marker not in data:
        logger.error('PROMPTFINISHER Pro runtime asset is missing CSRF placeholder')
        return render(request, 'proaccess/asset_missing.html', status=503)
    data = data.replace(marker, csrf_token.encode('ascii'))

    # The verified runtime asset remains immutable on disk. Add only
    # session-navigation links to the delivered response so users who land
    # directly in Pro can return to their own security domain or sign out.
    utility_marker = b'<div class="utility"><div class="max">'
    if utility_marker not in data:
        logger.error('PROMPTFINISHER Pro runtime asset is missing utility navigation marker')
        return render(request, 'proaccess/asset_missing.html', status=503)
    workspace_url = (
        reverse('ns_admin:dashboard')
        if internal_staff
        else reverse('portal:dashboard')
    )
    workspace_label = 'netstyle Admin' if internal_staff else 'Kundenportal'
    session_links = (
        f'<a href="{workspace_url}">{workspace_label}</a>'
        f'<a href="{reverse("accounts:logout")}">Abmelden</a>'
    ).encode('utf-8')
    data = data.replace(utility_marker, utility_marker + session_links, 1)

    if ui_v2:
        data = _remove_v2_source_status(data)
        try:
            data = _inject_v2_ui(
                data,
                language_cookie=request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME, 'de'),
                prepaint_guard=True,
            )
        except GoldenMasterIntegrityError:
            logger.exception('PROMPTFINISHER Pro V2 UI injection failed')
            return render(request, 'proaccess/asset_missing.html', status=503)

    response = HttpResponse(_inject_cookie_notice(data), content_type='text/html; charset=utf-8')
    response['Cache-Control'] = 'private, no-store'
    if not internal_staff and not request.COOKIES.get(DEVICE_COOKIE):
        _set_device_cookie(response, _device_cookie(request))
    return response


@login_required
@xframe_options_sameorigin
def content(request):
    return _pro_runtime_response(request, ui_v2=True)


@login_required
@xframe_options_sameorigin
def legacy_content(request):
    """Serve the pre-redesign Pro runtime as a permanent rollback/reference route."""
    return _pro_runtime_response(request, ui_v2=False)


def _free_runtime_response(request, *, ui_v2=False):
    """Serve FREE 1.2.4 without mutating the verified Golden Master on disk.

    The current V2 route activates database-backed composition through the
    additive bridge. The permanent /free-old/ rollback route keeps the original
    local composer and therefore receives no server-composition marker.
    """
    try:
        data = read_verified_asset(settings.FREE_GOLDEN_MASTER_PATH, settings.FREE_GOLDEN_MASTER_SHA256)
    except GoldenMasterIntegrityError:
        logger.exception('PROMPTFINISHER Free Golden Master failed integrity validation')
        return HttpResponse('PROMPTFINISHER Free ist vorübergehend nicht verfügbar.', status=503)

    marker = b'</body></html>'
    bridge = b'<script src="/static/js/free_catalog_bridge.20260918.js?v=' + V2_ASSET_REV + b'" defer></script>'
    if data.count(marker) != 1:
        logger.error('PROMPTFINISHER Free Golden Master has unexpected closing markup')
        return HttpResponse('PROMPTFINISHER Free ist vorübergehend nicht verfügbar.', status=503)
    data = data.replace(marker, bridge + marker)

    if ui_v2:
        head_marker = b'</head>'
        if data.count(head_marker) != 1:
            logger.error('PROMPTFINISHER Free Golden Master has unexpected head markup')
            return HttpResponse('PROMPTFINISHER Free ist vorübergehend nicht verfügbar.', status=503)
        csrf_token = get_token(request).encode('ascii')
        compose_marker = (
            b'<meta name="pm-free-compose" content="server" data-csrf="'
            + csrf_token
            + b'">'
        )
        data = data.replace(head_marker, compose_marker + head_marker, 1)
        data = _remove_v2_source_status(data)
        try:
            data = _inject_v2_ui(data, language_cookie=request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME, 'de'))
        except GoldenMasterIntegrityError:
            logger.exception('PROMPTFINISHER Free V2 UI injection failed')
            return HttpResponse('PROMPTFINISHER Free ist vorübergehend nicht verfügbar.', status=503)

    response = HttpResponse(_inject_cookie_notice(data), content_type='text/html; charset=utf-8')
    response['Cache-Control'] = (
        'private, no-store'
        if ui_v2
        else 'public, max-age=300'
    )
    return response


def free_content(request):
    """Serve current Free with a DB-backed legacy-contract composer."""
    return _free_runtime_response(request, ui_v2=True)


def free_old_content(request):
    """Serve the pre-redesign Free UI as a permanent rollback/reference route."""
    return _free_runtime_response(request, ui_v2=False)
