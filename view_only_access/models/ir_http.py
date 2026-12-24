from odoo import models
from odoo.exceptions import AccessDenied
from odoo.http import request


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _auth_method_bearer(cls):
        """Closes the API routes (/json/2), with a key made before the role or with a session."""
        super()._auth_method_bearer()
        if request.env['base']._view_only_uid():
            raise AccessDenied()

    def session_info(self):
        """Tells the web client, which then leaves out what no view holds (static/src)."""
        info = super().session_info()
        info['view_only_access'] = self.env['base']._view_only_uid()
        return info
