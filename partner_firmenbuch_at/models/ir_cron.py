# Copyright 2026 Biricon IT Services GmbH
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from odoo import models

from .cron_budget import note_round


class IrCron(models.Model):
    _inherit = "ir.cron"

    def _callback(self, cron_name, server_action_id):
        # the time limit of the cron worker counts for all jobs of a round together
        try:
            note_round()
        except Exception:  # noqa: BLE001 - the budget falls back to the time of the job alone
            pass
        return super()._callback(cron_name, server_action_id)
