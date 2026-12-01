from io import StringIO
from unittest.mock import patch

from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.legal.models import ConsumerContractDeclaration, LegalDocument
from apps.notifications.models import EmailTemplate


class CurrentLegalDocumentSeedTests(TestCase):
    def test_seed_installs_complete_active_legal_set(self):
        out = StringIO()
        call_command('seed_legal_documents_2026', vat_id='DE123456789', stdout=out)

        expected = {
            'imprint', 'privacy', 'withdrawal',
            'terms', 'license', 'accessibility',
        }
        active = set(
            LegalDocument.objects.filter(active=True)
            .values_list('doc_type', flat=True)
        )
        self.assertEqual(active, expected)
        self.assertTrue(
            LegalDocument.objects.filter(
                doc_type='imprint',
                active=True,
                content__icontains='§ 5 Digitale-Dienste-Gesetz',
            ).exists()
        )
        self.assertTrue(
            LegalDocument.objects.filter(
                doc_type='privacy',
                active=True,
                content__icontains='Landesbeauftragte für Datenschutz',
            ).exists()
        )
        self.assertTrue(
            EmailTemplate.objects.filter(
                code='withdrawal_received',
                active=True,
            ).exists()
        )
        self.assertTrue(
            EmailTemplate.objects.filter(
                code='cancellation_received',
                active=True,
            ).exists()
        )
        for doc_type in expected:
            response = self.client.get(f'/legal/{doc_type}/')
            self.assertEqual(response.status_code, 200, doc_type)

    def test_public_legal_footer_uses_grouped_navigation_and_actions(self):
        call_command('seed_legal_documents_2026', vat_id='DE123456789', stdout=StringIO())
        for document in ('privacy', 'imprint', 'terms', 'license', 'accessibility'):
            with self.subTest(document=document):
                response = self.client.get(f'/legal/{document}/')
                self.assertEqual(response.status_code, 200)
                html = response.content.decode()
                self.assertIn('class="legal-document-footer"', html)
                self.assertIn('class="legal-footer-nav"', html)
                self.assertIn('class="legal-footer-actions"', html)
                self.assertIn('class="legal-footer-home"', html)
                self.assertEqual(html.count('href="/vertraege-kuendigen/"'), 1)
                self.assertEqual(html.count('href="/vertrag-widerrufen/"'), 1)
                self.assertLess(html.index('class="legal-footer-nav"'),
                                html.index('class="legal-footer-actions"'))

    def test_reseed_replaces_active_version_without_duplicates(self):
        call_command('seed_legal_documents_2026', vat_id='DE123456789', stdout=StringIO())
        call_command('seed_legal_documents_2026', stdout=StringIO())
        for doc_type in (
            'imprint', 'privacy', 'withdrawal',
            'terms', 'license', 'accessibility',
        ):
            self.assertEqual(
                LegalDocument.objects.filter(doc_type=doc_type, active=True).count(),
                1,
            )

    def test_privacy_revision_preserves_old_document(self):
        old = LegalDocument.objects.create(
            doc_type='privacy', version='2026-09-28',
            content='Historischer Datenschutztext', valid_from=timezone.now(), active=True,
        )
        call_command('seed_legal_documents_2026', vat_id='DE123456789', stdout=StringIO())
        old.refresh_from_db()
        self.assertEqual(old.content, 'Historischer Datenschutztext')
        self.assertFalse(old.active)
        new = LegalDocument.objects.get(doc_type='privacy', active=True)
        self.assertTrue(new.version.startswith('2026-12-01'))
        self.assertIn('pf_cookie_notice_v1', new.content)
        self.assertIn('180 Tage', new.content)
        self.assertIn('pm_device_v2', new.content)

    def test_reseed_preserves_previous_imprint_content(self):
        call_command('seed_legal_documents_2026', vat_id='DE123456789', stdout=StringIO())
        old = LegalDocument.objects.get(doc_type='imprint', active=True)
        content, valid_from = old.content, old.valid_from
        call_command('seed_legal_documents_2026', vat_id='DE987654321', stdout=StringIO())
        old.refresh_from_db()
        self.assertEqual(old.content, content)
        self.assertEqual(old.valid_from, valid_from)
        self.assertFalse(old.active)
        self.assertNotEqual(LegalDocument.objects.get(doc_type='imprint', active=True).pk, old.pk)

    def test_published_document_must_be_replaced_by_new_version(self):
        from apps.core.admin_forms import LegalDocumentForm
        existing = LegalDocument.objects.create(
            doc_type='terms', version='old', content='Old terms',
            valid_from=timezone.now(), active=True,
        )
        data = {
            'doc_type': 'terms', 'version': 'old', 'content': 'Changed terms',
            'valid_from': existing.valid_from.isoformat(), 'active': False,
        }
        edit = LegalDocumentForm(data, instance=existing)
        self.assertFalse(edit.is_valid())
        self.assertTrue(edit.non_field_errors())
        data['version'] = 'new'
        new = LegalDocumentForm(data)
        self.assertTrue(new.is_valid(), new.errors)

    def test_incomplete_dispute_resolution_details_fail_closed(self):
        with self.assertRaises(CommandError):
            call_command('seed_legal_documents_2026', vat_id='DE123456789',
                         consumer_dispute='yes', dispute_name='', dispute_address='',
                         dispute_url='', stdout=StringIO())
        self.assertFalse(LegalDocument.objects.exists())

    def test_vat_number_rejects_non_numeric_characters(self):
        with self.assertRaises(CommandError):
            call_command('seed_legal_documents_2026', vat_id='DEABCDEFGHI', stdout=StringIO())

    @override_settings(ENVIRONMENT='production')
    def test_production_seed_requires_verified_vat_id(self):
        with self.assertRaisesMessage(CommandError, 'NETSTYLE_VAT_ID'):
            call_command(
                'seed_legal_documents_2026',
                vat_id='',
                stdout=StringIO(),
            )


class ConsumerContractFunctionTests(TestCase):
    def setUp(self):
        cache.clear()
        EmailTemplate.objects.create(
            code='withdrawal_received',
            subject='Widerruf',
            body_text='{name} {contract_reference} {submitted_at} {declaration_id}',
            active=True,
        )
        EmailTemplate.objects.create(
            code='cancellation_received',
            subject='Kündigung',
            body_text=(
                '{name} {contract_reference} {submitted_at} {declaration_id} '
                '{cancellation_kind} {requested_end_date} {reason}'
            ),
            active=True,
        )

    def test_withdrawal_is_public_and_creates_timestamped_declaration(self):
        self.assertEqual(self.client.get('/vertrag-widerrufen/').status_code, 200)
        with patch('apps.notifications.services.queue_email') as queue:
            response = self.client.post(
                '/vertrag-widerrufen/',
                {
                    'name': 'Private Kundin',
                    'email': 'private@example.test',
                    'contract_reference': 'PM-ORDER-1001',
                },
            )
        self.assertEqual(response.status_code, 200)
        declaration = ConsumerContractDeclaration.objects.get(kind='withdrawal')
        self.assertEqual(declaration.email, 'private@example.test')
        self.assertEqual(declaration.contract_reference, 'PM-ORDER-1001')
        self.assertIsNotNone(declaration.submitted_at)
        queue.assert_called_once()
        self.assertContains(response, 'Widerruf eingegangen')
        self.assertIn('no-store', response['Cache-Control'])
        self.assertContains(response, str(declaration.id))

    def test_cancellation_requires_reason_for_extraordinary_case(self):
        response = self.client.post(
            '/vertraege-kuendigen/',
            {
                'cancellation_kind': 'extraordinary',
                'name': 'Private Kundin',
                'email': 'private@example.test',
                'contract_reference': 'PM-ORDER-1001',
                'reason': '',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ConsumerContractDeclaration.objects.count(), 0)
        self.assertContains(response, 'Bei einer außerordentlichen Kündigung ist der Kündigungsgrund erforderlich.')

    def test_cancellation_confirmation_is_recorded(self):
        with patch('apps.notifications.services.queue_email') as queue:
            response = self.client.post(
                '/vertraege-kuendigen/',
                {
                    'cancellation_kind': 'ordinary',
                    'name': 'Private Kundin',
                    'email': 'private@example.test',
                    'contract_reference': 'PM-ORDER-1001',
                    'reason': '',
                },
            )
        self.assertEqual(response.status_code, 200)
        declaration = ConsumerContractDeclaration.objects.get(kind='cancellation')
        self.assertEqual(declaration.cancellation_kind, 'ordinary')
        queue.assert_called_once()
        self.assertContains(response, 'Kündigung eingegangen')
        self.assertIn('no-store', response['Cache-Control'])


    def test_public_legal_layout_groups_language_selector_inside_branded_header(self):
        from pathlib import Path
        from django.template.loader import render_to_string

        for path in ('/vertrag-widerrufen/', '/vertraege-kuendigen/'):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                html = response.content.decode()
                self.assertIn('class="legal-page-head"', html)
                self.assertIn('class="legal-action-form"', html)
                self.assertIn('class="legal-page-main"', html)
                self.assertIn('class="language-switcher"', html)
                self.assertEqual(html.count('data-language-switcher'), 1)
                self.assertLess(html.index('class="legal-page-head"'), html.index('data-language-switcher'))
                self.assertLess(html.index('data-language-switcher'), html.index('</header>'))
                self.assertIn('name="csrfmiddlewaretoken"', html)
                self.assertIn('method="post"', html)
                self.assertEqual(html.count('/static/js/pf_cookie_notice.20261201.js'), 1)
                self.assertEqual(html.count('/static/css/pf_cookie_notice.20261201.css'), 1)
                self.assertIn('no-store', response['Cache-Control'])
        css = (Path(__file__).resolve().parents[2] / 'static/css/app.css').read_text(encoding='utf-8')
        self.assertIn('.legal-page-head .language-switcher', css)
        self.assertIn('.legal-page .legal-action-form .helptext', css)
        self.assertIn('@media(max-width:380px)', css)
        for name in ('legal_public.html', 'legal_action_success.html'):
            rendered = render_to_string(name, {
                'document_title': 'Beispieldokument',
                'document': {'version': '1', 'valid_from': None, 'content': 'Text'},
                'title': 'Bestätigung',
                'message': 'Eingegangen',
                'declaration': {'kind': 'withdrawal', 'name': 'Person', 'email': 'person@example.test'},
            })
            self.assertIn('class="legal-page-head"', rendered)
            self.assertEqual(rendered.count('data-language-switcher'), 1)
            self.assertLess(rendered.index('data-language-switcher'), rendered.index('</header>'))

    def test_netstyle_admin_can_process_consumer_declaration(self):
        declaration = ConsumerContractDeclaration.objects.create(
            kind='withdrawal',
            name='Private Kundin',
            email='private@example.test',
            contract_reference='PM-ORDER-1001',
        )
        admin = User.objects.create_superuser(
            email='legal.admin@example.test',
            password='Legal-Admin-Password-2026!',
            first_name='Legal',
            last_name='Admin',
            two_factor_required=False,
        )
        self.client.force_login(admin)
        session = self.client.session
        session['security_version'] = admin.security_version
        session.save()

        list_response = self.client.get('/ns-admin/legal/declarations/')
        self.assertEqual(list_response.status_code, 200)
        self.assertContains(list_response, 'PM-ORDER-1001')

        detail_path = f'/ns-admin/legal/declarations/{declaration.id}/'
        detail_response = self.client.get(detail_path)
        self.assertEqual(detail_response.status_code, 200)

        response = self.client.post(
            detail_path,
            {
                'status': 'completed',
                'internal_notes': 'Widerruf geprüft und verarbeitet.',
            },
        )
        self.assertEqual(response.status_code, 302)
        declaration.refresh_from_db()
        self.assertEqual(declaration.status, 'completed')
        self.assertIsNotNone(declaration.processed_at)
        self.assertEqual(
            declaration.internal_notes,
            'Widerruf geprüft und verarbeitet.',
        )

