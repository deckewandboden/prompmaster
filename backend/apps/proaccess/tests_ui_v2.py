from __future__ import annotations

import re

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User


class PROMPTFINISHERV2RouteIsolationTests(TestCase):
    """Protect the redesign/legacy split without touching Golden Master bytes."""

    def _staff_session(self):
        user = User.objects.create_user(
            'pm-v2-staff@example.test',
            'PROMPTFINISHER-V2-Strong-Password-2026!',
            first_name='PROMPTFINISHER',
            last_name='V2',
            is_staff=True,
            two_factor_required=True,
            totp_secret_enc='configured-for-test',
        )
        self.client.force_login(user)
        session = self.client.session
        session['security_version'] = user.security_version
        session['two_factor_ok'] = True
        session.save()
        return user

    def test_free_current_route_adds_v2_shell_but_legacy_route_does_not(self):
        current = self.client.get(reverse('free_product'))
        legacy = self.client.get(reverse('free_product_old'))

        self.assertEqual(current.status_code, 200)
        self.assertEqual(legacy.status_code, 200)
        self.assertEqual(current['Cache-Control'], 'private, no-store')
        self.assertEqual(legacy['Cache-Control'], 'public, max-age=300')

        current_html = current.content.decode('utf-8')
        legacy_html = legacy.content.decode('utf-8')

        self.assertIn('/static/js/free_catalog_bridge.20260918.js?v=20261023-review-l10n2', current_html)
        self.assertIn('/static/js/free_catalog_bridge.20260918.js?v=20261023-review-l10n2', legacy_html)
        self.assertRegex(
            current_html,
            r'<meta name="pm-free-compose" content="server" data-csrf="[A-Za-z0-9]+">',
        )
        self.assertNotIn('name="pm-free-compose"', legacy_html)

        self.assertIn('/static/css/promptfinisher_v2.20260922.css?v=20261023-review-l10n2', current_html)
        self.assertIn('/static/js/promptfinisher_ui_v2.20260922.js?v=20261023-review-l10n2', current_html)
        self.assertNotIn('/static/css/promptfinisher_v2.20260922.css', legacy_html)
        self.assertNotIn('/static/js/promptfinisher_ui_v2.20260922.js', legacy_html)
        self.assertIn('/static/js/promptfinisher_product_i18n.20261011.js?v=20261023-review-l10n2', current_html)
        self.assertNotIn('/static/js/promptfinisher_product_i18n.20261011.js', legacy_html)

        remote_logo = (
            'https://netstyle.de/public_pictures/'
            'netstyle%20Logo%20OHNE%20Netz%20FREIGESTELLT.png'
        )
        self.assertNotIn(remote_logo, current_html)
        self.assertNotIn(remote_logo, legacy_html)
        self.assertIn('/static/brand/promptfinisher-logo-hq.png', legacy_html)
        for html in (current_html, legacy_html):
            self.assertEqual(html.count('/static/js/pf_cookie_notice.20261201.js'), 1)
            self.assertEqual(html.count('/static/css/pf_cookie_notice.20261201.css'), 1)
            self.assertIn('href="/legal/privacy/"', html)
            self.assertNotIn('https://www.netstyle.de/cookie-richtlinie-eu/', html)

        # Free V2 intentionally removes the obsolete internal copy/source
        # status node. Account for that one V2-only DOM removal while proving
        # that the remaining response still matches the preserved legacy route.
        free_source_node = '<span class="copy-state" id="copyState"></span>'
        self.assertNotIn(free_source_node, current_html)
        self.assertIn(free_source_node, legacy_html)

        stripped = current_html.replace(
            '<link rel="stylesheet" href="/static/css/promptfinisher_v2.20260922.css?v=20261023-review-l10n2">',
            '',
        ).replace(
            '<script src="/static/js/promptfinisher_ui_v2.20260922.js?v=20261023-review-l10n2" defer></script>',
            '',
        ).replace(
            '<script src="/static/js/promptfinisher_product_i18n.20261011.js?v=20261023-review-l10n2" defer></script>',
            '',
        ).replace(
            'data:image/gif;base64,R0lGODlhAQABAAAAACw=',
            '/static/brand/promptfinisher-logo-hq.png',
        )
        stripped = re.sub(
            r'<meta name="pm-free-compose" content="server" data-csrf="[A-Za-z0-9]+">',
            '',
            stripped,
        )
        self.assertEqual(stripped, legacy_html.replace(free_source_node, '', 1))

    def test_free_v2_raw_html_advertises_cookie_locale_without_changing_legacy(self):
        """R5: raw HTTPS /free/ should expose the selected locale before JS runs."""
        languages = ('de', 'en', 'es', 'pt', 'tr', 'ru', 'pl', 'fr', 'it', 'nl')
        for language in languages:
            with self.subTest(language=language):
                self.client.cookies['promptfinisher_language'] = language
                current = self.client.get(reverse('free_product'))
                legacy = self.client.get(reverse('free_product_old'))
                self.assertEqual(current.status_code, 200)
                self.assertEqual(legacy.status_code, 200)
                self.assertTrue(current.content.startswith(
                    ('<html lang="' + language + '">').encode('ascii')
                ))
                self.assertTrue(legacy.content.startswith(b'<html lang="de">'))
                self.assertIn(b'promptfinisher_product_i18n.20261011.js', current.content)
                self.assertNotIn(b'promptfinisher_product_i18n.20261011.js', legacy.content)

    def test_free_v2_invalid_cookie_never_reflects_untrusted_html(self):
        for language in ('xx', 'pt-br', '<img src=x onerror=alert(1)>', ''):
            with self.subTest(language=language):
                self.client.cookies['promptfinisher_language'] = language
                response = self.client.get(reverse('free_product'))
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.content.startswith(b'<html lang="de">'))
                self.assertNotIn(b'<img src=x onerror=alert(1)>', response.content)

    def test_pro_v2_raw_html_advertises_cookie_locale_without_changing_legacy(self):
        self._staff_session()
        for language in ('de', 'en', 'es', 'pt', 'tr', 'ru', 'pl', 'fr', 'it', 'nl'):
            with self.subTest(language=language):
                self.client.cookies['promptfinisher_language'] = language
                current = self.client.get(reverse('proaccess:content'))
                legacy = self.client.get(reverse('pro_product_old'))
                self.assertEqual(current.status_code, 200)
                self.assertEqual(legacy.status_code, 200)
                self.assertTrue(current.content.startswith(
                    ('<html lang="' + language + '">').encode('ascii')
                ))
                self.assertTrue(legacy.content.startswith(b'<html lang="de">'))
                self.assertIn(b'promptfinisher_product_i18n.20261011.js', current.content)

    def test_pro_current_route_adds_v2_shell_but_legacy_route_does_not(self):
        self._staff_session()
        current = self.client.get(reverse('proaccess:content'))
        legacy = self.client.get(reverse('pro_product_old'))

        self.assertEqual(current.status_code, 200)
        self.assertEqual(legacy.status_code, 200)

        current_html = current.content.decode('utf-8')
        legacy_html = legacy.content.decode('utf-8')

        self.assertIn('/static/css/promptfinisher_v2.20260922.css?v=20261113-pro-prepaint-header1', current_html)
        self.assertIn('/static/js/promptfinisher_ui_v2.20260922.js?v=20261113-pro-prepaint-header1', current_html)
        self.assertNotIn('/static/css/promptfinisher_v2.20260922.css', legacy_html)
        self.assertNotIn('/static/js/promptfinisher_ui_v2.20260922.js', legacy_html)
        self.assertIn('/static/js/promptfinisher_product_i18n.20261011.js?v=20261023-review-l10n2', current_html)
        self.assertNotIn('/static/js/promptfinisher_product_i18n.20261011.js', legacy_html)

        remote_logo = (
            'https://netstyle.de/public_pictures/'
            'netstyle%20Logo%20OHNE%20Netz%20FREIGESTELLT.png'
        )
        self.assertNotIn(remote_logo, current_html)
        self.assertNotIn(remote_logo, legacy_html)
        self.assertIn('/static/brand/promptfinisher-logo-hq.png', legacy_html)
        for html in (current_html, legacy_html):
            self.assertEqual(html.count('/static/js/pf_cookie_notice.20261201.js'), 1)
            self.assertEqual(html.count('/static/css/pf_cookie_notice.20261201.css'), 1)
            self.assertIn('href="/legal/privacy/"', html)
            self.assertNotIn('https://www.netstyle.de/cookie-richtlinie-eu/', html)

        # V2 hides the internal source/provenance status without deleting the
        # node that the Pro server bridge updates during catalog/composition
        # state changes. Deleting it caused Firefox to fail with a null
        # textContent dereference.
        self.assertIn(
            '<span class="char-info" id="charInfo" hidden aria-hidden="true"></span>',
            current_html,
        )
        self.assertNotIn(
            '<span class="char-info" id="charInfo"></span>',
            current_html,
        )
        self.assertIn(
            '<span class="char-info" id="charInfo"></span>',
            legacy_html,
        )

        # Session links and the server runtime bridge must exist on both routes.
        for html in (current_html, legacy_html):
            self.assertIn('href="/ns-admin/"', html)
            self.assertIn('href="/auth/logout/"', html)
            self.assertIn('/api/v1/prompts/?product=PRO', html)
            self.assertIn('/api/v1/prompts/compose/', html)

    def test_pro_v2_never_paints_legacy_shell_before_current_ui(self):
        """Block old-layout flash without modifying verified runtime masters."""
        from django.conf import settings

        self._staff_session()
        current = self.client.get(reverse('proaccess:content'))
        legacy = self.client.get(reverse('pro_product_old'))
        self.assertEqual(current.status_code, 200)
        self.assertEqual(legacy.status_code, 200)

        html = current.content.decode('utf-8')
        old = legacy.content.decode('utf-8')
        guard = '<style id="pmv2-prepaint-guard">body{opacity:0!important}</style>'
        self.assertIn(guard, html)
        self.assertIn('/static/css/promptfinisher_v2.20260922.css?v=20261113-pro-prepaint-header1', html)
        self.assertIn('/static/js/promptfinisher_ui_v2.20260922.js?v=20261113-pro-prepaint-header1', html)
        self.assertLess(html.index(guard), html.index('</head>'))
        self.assertNotIn('pmv2-prepaint-guard', old)
        self.assertIn('<noscript><style>body{opacity:1!important}</style></noscript>', html)
        self.assertIn('window.addEventListener("load",function(){', html)

        js = (
            settings.BASE_DIR / 'static' / 'js' / 'promptfinisher_ui_v2.20260922.js'
        ).read_text(encoding='utf-8')
        old_removed = js.index('if (oldMain.isConnected) oldMain.remove();')
        now_visible = js.index("document.getElementById('pmv2-prepaint-guard')?.remove();")
        self.assertLess(old_removed, now_visible)

        # Free stays unchanged; the source-only legacy routes have no guard.
        free = self.client.get(reverse('free_product'))
        self.assertNotIn(b'pmv2-prepaint-guard', free.content)

    def test_pro_navigation_actions_are_real_single_line_buttons(self):
        """Both right-side links must be aligned and reachable, including mobile."""
        from django.conf import settings

        js = (
            settings.BASE_DIR / 'static' / 'js' / 'promptfinisher_ui_v2.20260922.js'
        ).read_text(encoding='utf-8')
        css = (
            settings.BASE_DIR / 'static' / 'css' / 'promptfinisher_v2.20260922.css'
        ).read_text(encoding='utf-8')
        self.assertIn("cta.className = 'pmv2-header-cta';", js)
        self.assertIn("logout.className = 'pmv2-logout';", js)
        self.assertIn("logout.href = logoutLink.href;", js)
        self.assertIn("logout.textContent = localizedLogout();", js)
        self.assertIn('min-width:max-content;', css)
        self.assertIn('white-space:nowrap;', css)
        self.assertIn('.pmv2-logout{', css)
        self.assertIn('min-height:44px;', css)
        self.assertIn('body.pmv2-pro .pmv2-header-actions{', css)
        self.assertNotIn('.pmv2-logout{display:none}', css)

    def test_pro_v2_tasks_use_one_flat_balanced_grid_with_category_labels(self):
        from django.conf import settings

        js = (settings.BASE_DIR / 'static' / 'js' / 'promptfinisher_ui_v2.20260922.js').read_text(encoding='utf-8')
        css = (settings.BASE_DIR / 'static' / 'css' / 'promptfinisher_v2.20260922.css').read_text(encoding='utf-8')

        # One generic layout for every app/category shape: category headings are
        # converted to per-card labels and the cards themselves stay flat.
        self.assertIn("node.classList.contains('task-area')", js)
        self.assertIn("chip.className = 'pmv2-task-area-chip'", js)
        self.assertIn("content.insertBefore(chip, content.firstChild)", js)
        self.assertIn("grid.dataset.pmv2Layout = 'flat-balanced-grid'", js)

        # No category-column balancing or single-category special cases remain.
        self.assertNotIn("pmv2-task-column", js)
        self.assertNotIn("pmv2-task-area-mirror", js)
        self.assertNotIn("Math.ceil(totalTasks / 2)", js)
        self.assertNotIn("pmv2-task-grid-single-area", js)

        # Desktop is always two columns, mobile one column.
        self.assertIn(
            'grid-template-columns:repeat(2,minmax(0,1fr))!important',
            css,
        )
        self.assertIn('.pmv2-pro .pmv2-task-area-chip{', css)
        self.assertIn(
            '@media(max-width:850px){\n  .pmv2-pro .task-grid{grid-template-columns:1fr!important}',
            css,
        )
        self.assertIn('color:#06101f!important;', css)
        self.assertIn('-webkit-text-fill-color:#06101f!important;', css)
        self.assertIn('button.pmv2-review-edit[data-pmv2-edit]', css)
        self.assertIn('.pmv2 .pmv2-review-card.missing{', css)
        self.assertIn('.pmv2 .pmv2-review-flow-step.missing,', css)
        self.assertIn('data-pmv2-review="context"', js)
        self.assertIn('data-pmv2-review="focus"', js)
        self.assertIn('data-pmv2-edit="4"', js)
        self.assertIn('data-pmv2-edit="6"', js)
        self.assertIn("firstMissing?.focus({preventScroll:true})", js)
        self.assertIn("button.classList.toggle('missing', missing)", js)
        self.assertIn('color:#050a14!important;', css)
        self.assertIn("cta.href = '/checkout/?quantity=1';", js)
        self.assertNotIn("cta.href = '/portal/licenses/buy/?quantity=1';", js)

        # Presentation polish: technical lifecycle/source metadata stays in the
        # runtime contract but is not shown on Pro task cards. Dark modal lists
        # must explicitly override the legacy light-theme text color.
        self.assertIn('.pmv2-pro #taskGrid .task-meta{display:none!important}', css)
        self.assertIn('.pmv2 .modal-body li{color:#dbe7f0!important}', css)
        self.assertIn('.pmv2 .price span,', css)
        self.assertIn('color:#a9bdcc!important', css)


    def test_pro_legacy_route_keeps_the_same_authentication_boundary(self):
        response = self.client.get(reverse('pro_product_old'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/auth/login/', response.url)

    def test_legacy_route_names_are_stable_and_explicit(self):
        self.assertEqual(reverse('free_product_old'), '/free-old/')
        self.assertEqual(reverse('pro_product_old'), '/pro-old/')
