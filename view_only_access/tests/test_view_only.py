import json
from datetime import datetime, timedelta
from unittest.mock import patch

from lxml import etree

from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.tools import mute_logger
from odoo.tests import HttpCase, TransactionCase, new_test_user, tagged
from odoo.tests.common import JsonRpcException

from ..models.showing import button_shows


@tagged('post_install', '-at_install')
class TestViewOnly(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.viewer = new_test_user(cls.env, login='viewer', password='viewer-pass-1', groups='view_only_access.group_view_only')
        cls.plain = new_test_user(cls.env, login='plain', groups='base.group_user,base.group_partner_manager')
        cls.partner = cls.env['res.partner'].create({'name': 'Someone'})

    def test_it_holds_every_app_group_it_was_not_given(self):
        group = self.env['res.groups'].create({'name': 'Some App Manager'})
        self.assertNotIn(group, self.plain.all_group_ids)
        self.assertIn(group.id, self.viewer._get_group_ids())

    def test_it_sees_a_menu_of_a_group_it_was_not_given(self):
        group = self.env['res.groups'].create({'name': 'Some App Manager'})
        action = self.env['ir.actions.act_window'].create(
            {'name': 'Partners', 'res_model': 'res.partner', 'view_mode': 'list,form'})
        menu = self.env['ir.ui.menu'].create({
            'name': 'Some App', 'action': 'ir.actions.act_window,%s' % action.id,
            'group_ids': [(6, 0, group.ids)]})
        Menu = self.env['ir.ui.menu']
        self.assertIn(menu.id, Menu.with_user(self.viewer)._visible_menu_ids())
        self.assertNotIn(menu.id, Menu.with_user(self.plain)._visible_menu_ids())

    def test_it_creates_changes_and_deletes_nothing(self):
        Partner = self.env['res.partner'].with_user(self.viewer)
        with self.assertRaises(AccessError):
            Partner.create({'name': 'New'})
        with self.assertRaises(AccessError):
            self.partner.with_user(self.viewer).write({'name': 'Changed'})
        with self.assertRaises(AccessError):
            self.partner.with_user(self.viewer).unlink()

    def test_it_posts_nothing_in_the_chatter(self):
        with self.assertRaises(AccessError):
            self.partner.with_user(self.viewer).message_post(body="Hello")

    def test_sudo_on_its_behalf_changes_nothing_either(self):
        with self.assertRaises(AccessError):
            self.partner.with_user(self.viewer).sudo().write({'name': 'Changed'})

    def test_a_page_load_changes_nothing_in_its_name(self):
        partner = self.partner.with_user(self.viewer)
        with patch('odoo.addons.view_only_access.models.base._serving_a_page', return_value=True):
            self.assertFalse(partner.has_access('write'))
            with self.assertRaises(AccessError):
                partner.write({'name': 'Changed'})
            # Odoo's own bookkeeping while it serves the page runs as superuser.
            partner.sudo().write({'comment': 'visited'})

    def test_it_sends_no_email(self):
        with self.assertRaises(AccessError):
            self.env['mail.mail'].with_user(self.viewer).create({'subject': 'Hi', 'email_to': 'a@example.com'})
        template = self.env['mail.template'].create({
            'name': 'Hello', 'model_id': self.env.ref('base.model_res_partner').id,
            'subject': 'Hello', 'email_to': 'a@example.com', 'body_html': '<p>Hello</p>'})
        with self.assertRaises(AccessError):
            template.with_user(self.viewer).send_mail(self.partner.id)
        with self.assertRaises(AccessError):
            self.env['mail.compose.message'].with_user(self.viewer).create({
                'composition_mode': 'mass_mail', 'model': 'res.partner',
                'res_ids': str(self.partner.ids), 'subject': 'Hi', 'body': '<p>Hi</p>',
            }).action_send_mail()

    def test_it_exports_no_rows(self):
        with self.assertRaises(UserError):
            self.partner.with_user(self.viewer).export_data(['name'])

    def test_it_is_not_an_administrator_and_cannot_export(self):
        self.assertFalse(self.viewer.has_group('base.group_system'))
        self.assertFalse(self.viewer.has_group('base.group_erp_manager'))
        self.assertFalse(self.viewer.has_group('base.group_allow_export'))

    def test_its_stored_groups_are_unchanged(self):
        self.assertIn(self.env.ref('view_only_access.group_view_only'), self.viewer.group_ids)
        self.assertNotIn(self.env.ref('base.group_system'), self.viewer.group_ids)

    def test_its_first_sign_in_sets_its_own_time_zone(self):
        self.viewer.with_user(self.viewer).write({'tz': 'Africa/Cairo'})
        self.assertEqual(self.viewer.tz, 'Africa/Cairo')
        with self.assertRaises(AccessError):
            self.plain.with_user(self.viewer).write({'tz': 'Africa/Cairo'})
        with self.assertRaises(AccessError):
            self.viewer.with_user(self.viewer).write({'tz': 'Africa/Cairo', 'name': 'Other'})

    def test_other_users_are_untouched(self):
        self.partner.with_user(self.plain).write({'name': 'Changed'})
        self.assertEqual(self.partner.name, 'Changed')

    def test_no_screen_offers_new_edit_or_delete(self):
        for kind in ('list', 'form'):
            views = self.env['res.partner'].with_user(self.viewer).get_views([(False, kind)])
            arch = etree.fromstring(views['views'][kind]['arch'])
            self.assertEqual([arch.get(key) for key in ('create', 'edit', 'delete')], ['False'] * 3)
            self.assertFalse(arch.xpath("//field[not(@readonly='1')]"))

    def test_only_buttons_that_show_are_kept(self):
        for name in ('action_view_invoices', 'action_print', 'action_preview', 'action_previous_month'):
            self.assertTrue(button_shows(name), name)
        for name in ('action_approve', 'action_confirm', 'action_export_xlsx', 'write', 'name_create', False):
            self.assertFalse(button_shows(name), name)


@tagged('post_install', '-at_install')
class TestViewOnlySignsIn(HttpCase):

    def setUp(self):
        super().setUp()
        self.viewer = new_test_user(self.env, login='viewer2', password='viewer2-pass-1',
                                    groups='view_only_access.group_view_only')

    def sign_in(self):
        self.authenticate(None, None)
        return self.url_open('/web/login', data={
            'login': 'viewer2', 'password': 'viewer2-pass-1', 'csrf_token': http.Request.csrf_token(self),
        }, timeout=120)

    def assertRefused(self, route, model, method, args):
        with self.assertRaises(JsonRpcException) as caught, mute_logger('odoo.http'):
            self.make_jsonrpc_request(route, {'model': model, 'method': method, 'args': args, 'kwargs': {}})
        self.assertIn('AccessError', str(caught.exception))

    def test_it_signs_in_through_the_login_page(self):
        response = self.sign_in()
        self.assertEqual(response.status_code, 200)
        self.assertIn('/odoo', response.url)

    def test_a_change_sent_from_the_page_is_still_refused(self):
        self.sign_in()
        self.assertRefused('/web/dataset/call_kw/res.partner/write', 'res.partner', 'write',
                           [self.viewer.partner_id.ids, {'name': 'Changed'}])
        self.assertNotEqual(self.viewer.partner_id.name, 'Changed')

    def test_a_wizard_button_that_does_more_than_show_is_refused(self):
        wizard = self.env['base.partner.merge.automatic.wizard'].with_user(self.viewer).create({})
        self.sign_in()
        self.assertRefused('/web/dataset/call_button', 'base.partner.merge.automatic.wizard',
                           'action_start_manual_process', [wizard.ids])

    def test_it_is_refused_over_xml_rpc(self):
        new_test_user(self.env, login='staff', password='staff-pass-1', groups='base.group_user')
        db = self.env.cr.dbname
        self.assertTrue(self.xmlrpc_common.authenticate(db, 'staff', 'staff-pass-1', {}))
        with mute_logger('odoo.http'):
            self.assertFalse(self.xmlrpc_common.authenticate(db, 'viewer2', 'viewer2-pass-1', {}))

    def test_an_api_key_made_before_the_role_stops_working(self):
        user = new_test_user(self.env, login='staff2', password='staff2-pass-1', groups='base.group_user')
        key = self.env['res.users.apikeys'].with_user(user)._generate(
            'rpc', 'key', datetime.now() + timedelta(hours=12))

        def call():
            return self.url_open('/json/2/res.partner/search_count', data=json.dumps({'domain': []}), headers={
                'Authorization': 'Bearer %s' % key, 'Content-Type': 'application/json',
                'X-Odoo-Database': self.env.cr.dbname})

        self.assertEqual(call().status_code, 200)
        user.group_ids += self.env.ref('view_only_access.group_view_only')
        with mute_logger('odoo.http'):
            self.assertIn(call().status_code, (401, 403))
