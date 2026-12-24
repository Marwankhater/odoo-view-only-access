from lxml import etree

from odoo.exceptions import AccessError
from odoo.tools import mute_logger
from odoo.tests import HttpCase, TransactionCase, new_test_user, tagged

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

    def test_it_signs_in_and_the_web_client_opens(self):
        new_test_user(self.env, login='viewer2', password='viewer2-pass-1',
                      groups='view_only_access.group_view_only')
        self.authenticate('viewer2', 'viewer2-pass-1')
        response = self.url_open('/odoo', allow_redirects=False, timeout=120)
        self.assertEqual(response.status_code, 200, response.headers.get('Location'))

    def test_a_change_sent_from_the_page_is_still_refused(self):
        viewer = new_test_user(self.env, login='viewer3', password='viewer3-pass-1',
                               groups='view_only_access.group_view_only')
        self.authenticate('viewer3', 'viewer3-pass-1')
        with self.assertRaises(Exception), mute_logger('odoo.http'):
            self.make_jsonrpc_request('/web/dataset/call_kw/res.partner/write', {
                'model': 'res.partner', 'method': 'write',
                'args': [viewer.partner_id.ids, {'name': 'Changed'}], 'kwargs': {},
            })
        self.assertNotEqual(viewer.partner_id.name, 'Changed')
