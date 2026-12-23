"""Sends the sign-up and password codes, and checks that an address can receive mail at all.

Works with any mail service that gives you SMTP details. Set SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD and MAIL_FROM
(see .env.example). They are secrets: keep them in .env or in the host's settings.
"""
from __future__ import annotations
import smtplib, ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid, parseaddr

from .db import setting

SITE = "https://neet-forecast.vercel.app"
# Services that hand out throwaway inboxes. The code proves an inbox exists; this only stops the best-known ones.
THROWAWAY = set("""10minutemail.com 10minutemail.net 20minutemail.com burnermail.io byom.de crazymailing.com discard.email dispostable.com dropmail.me
emailondeck.com emailtemporanea.com fakeinbox.com fakemail.net getairmail.com getnada.com grr.la guerrillamail.biz guerrillamail.com guerrillamail.de
guerrillamail.info guerrillamail.net guerrillamail.org guerrillamailblock.com harakirimail.com inboxbear.com inboxkitten.com mail-temp.com mail.tm mailcatch.com
maildrop.cc mailinator.com mailinator.net mailnesia.com mailpoof.com mailsac.com mailtemp.net mintemail.com moakt.cc moakt.com mohmal.com mytemp.email nada.email
sharklasers.com spam4.me spamgourmet.com temp-mail.io temp-mail.org tempail.com tempinbox.com tempmail.com tempmail.dev tempmail.net tempmail.plus tempmailo.com
tempr.email throwawaymail.com tmpmail.net tmpmail.org trashmail.com trashmail.de trashmail.net yopmail.com yopmail.fr yopmail.net""".split())


class NotSent(Exception):
    """refused: the address itself was turned down, so trying again will not help."""
    def __init__(self, refused: bool): super().__init__("not sent"); self.refused = refused


def _from() -> str: return setting("MAIL_FROM") or setting("SMTP_USER")
def enabled() -> bool: return bool(setting("SMTP_HOST") and "@" in _from())


def takes_mail(domain: str) -> bool:
    """Whether the domain names a mail server. When DNS cannot be reached the answer is yes, so a hiccup never blocks a student."""
    try: import dns.exception, dns.resolver
    except ImportError: return True          # a personal copy can do without it
    try: rows = dns.resolver.resolve(domain, "MX", lifetime=4)
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.name.LabelTooLong, dns.name.EmptyLabel): return False
    except (dns.exception.DNSException, OSError, UnicodeError): return True
    return any(str(r.exchange) != "." for r in rows)      # a single "." means "this domain never receives mail"


def problem(email: str) -> str | None:
    domain = email.rpartition("@")[2]
    if any(domain == d or domain.endswith("." + d) for d in THROWAWAY): return "Use your own email. Throwaway inboxes are not accepted."
    if not takes_mail(domain): return f"{domain} cannot receive email. Check the spelling of the address."
    return None


def send(to: str, subject: str, text: str, html: str):
    m = EmailMessage(); name, addr = parseaddr(_from())
    m["Subject"], m["From"], m["To"], m["Message-ID"] = subject, formataddr((name or "NEET Forecast", addr)), to, make_msgid(domain=addr.rpartition("@")[2])
    m["Auto-Submitted"] = "auto-generated"
    m.set_content(text); m.add_alternative(html, subtype="html")
    host, port, tls = setting("SMTP_HOST"), int(setting("SMTP_PORT") or 465), ssl.create_default_context()
    local = host in ("127.0.0.1", "localhost")            # a test server on this computer has no certificate
    try:
        with (smtplib.SMTP_SSL(host, port, timeout=12, context=tls) if port == 465 else smtplib.SMTP(host, port, timeout=12)) as s:
            if port != 465 and not local: s.starttls(context=tls)
            if setting("SMTP_USER"): s.login(setting("SMTP_USER"), setting("SMTP_PASSWORD"))
            s.send_message(m)
    except smtplib.SMTPRecipientsRefused as e:
        raise NotSent(all(500 <= c < 600 for c, _ in e.recipients.values())) from None
    except (smtplib.SMTPException, OSError, ValueError) as e:
        print("Mail problem:", type(e).__name__)          # the message can hold addresses or server details, so it is not logged
        raise NotSent(False) from None


WHAT = {"signup": ("Confirm your email", "Enter this code to finish creating your NEET Forecast account."),
        "verify": ("Confirm your email", "Enter this code to finish signing in to NEET Forecast."),
        "reset": ("Choose a new password", "Enter this code to set a new password for NEET Forecast.")}


def send_code(kind: str, to: str, code: str, minutes: int):
    title, line = WHAT[kind]; note = f"It works for {minutes} minutes. We will never ask you for it by phone or message. If you did not ask for this, ignore this email."
    html = f"""<!DOCTYPE html><html lang="en"><body style="margin:0;background:#f5f4f8;font-family:Segoe UI,Helvetica,Arial,sans-serif;color:#191623">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:32px 16px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:480px;background:#fff;border-radius:16px">
<tr><td style="background:#2c1040;border-radius:16px 16px 0 0;padding:22px 28px;color:#fff;font-size:18px"><b>NEET</b> Forecast</td></tr>
<tr><td style="padding:28px"><h1 style="margin:0 0 10px;font-size:24px">{title}</h1><p style="margin:0 0 22px;font-size:16px;line-height:1.5">{line}</p>
<p style="margin:0 0 22px;padding:18px;background:#fce7f0;border-radius:12px;text-align:center;font-size:34px;font-weight:700;letter-spacing:8px;color:#8d0f43">{code}</p>
<p style="margin:0;font-size:14px;line-height:1.5;color:#564f66">{note}</p></td></tr></table>
<p style="font-size:13px;color:#564f66"><a href="{SITE}" style="color:#564f66">neet-forecast.vercel.app</a></p></td></tr></table></body></html>"""
    send(to, f"{code} is your NEET Forecast code", f"{title}\n\n{line}\n\n{code}\n\n{note}\n\n{SITE}\n", html)
