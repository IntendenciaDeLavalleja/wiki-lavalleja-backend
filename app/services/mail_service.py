import logging
from threading import Thread
from flask import current_app, render_template
from flask_mail import Message

from app.extensions import mail


class MailService:
    def _send_async_email(self, app, msg, code_for_log=None):
        with app.app_context():
            try:
                app.logger.info(
                    "Connecting to SMTP %s:%s (SSL: %s, TLS: %s)",
                    app.config.get('MAIL_SERVER'),
                    app.config.get('MAIL_PORT'),
                    app.config.get('MAIL_USE_SSL'),
                    app.config.get('MAIL_USE_TLS'),
                )
                # In production, never log the 2FA code. The
                # ``ENABLE_2FA_CODE_LOGGING`` env var has been removed; if a
                # developer needs to see the code during local testing, they
                # can enable debug mode and inspect
                # the email log template separately.
                if code_for_log and app.debug:
                    app.logger.info(
                        "[DEV] 2FA code generated for recipients %s",
                        msg.recipients,
                    )

                mail.send(msg)
                app.logger.info(
                    "Email sent successfully to %s",
                    msg.recipients,
                )
            except Exception as e:
                app.logger.exception(
                    "CRITICAL: Failed to send email to %s: %s",
                    msg.recipients,
                    e,
                )
                raise

    def send_email(
        self,
        subject,
        recipients,
        template,
        code_for_log=None,
        sync=False,
        attachments=None,
        **kwargs,
    ):
        app = current_app._get_current_object()
        msg = Message(subject, recipients=recipients)
        msg.html = render_template(template, **kwargs)

        if attachments:
            for att in attachments:
                msg.attach(
                    filename=att['filename'],
                    content_type=att['content_type'],
                    data=att['data']
                )

        if sync or app.debug:
            self._send_async_email(app, msg, code_for_log)
        else:
            thr = Thread(
                target=self._send_async_email,
                args=(app, msg, code_for_log),
            )
            thr.start()

    def send_admin_2fa_code(self, user, code):
        try:
            self.send_email(
                subject="Código de Verificación - Admin Panel",
                recipients=[user.email],
                template='emails/admin_2fa_code.html',
                code_for_log=code,
                code=code,
                user=user
            )
        except Exception as e:
            logging.error(f"Error preparing 2FA email: {e}")


mail_service = MailService()


def send_2fa_email(to_email, code):
    mail_service.send_email(
        subject="[Admin Panel] Código de Verificación",
        recipients=[to_email],
        template='emails/admin_2fa_code.html',
        code_for_log=code,
        code=code,
        sync=True
    )
