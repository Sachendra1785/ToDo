import os
import ssl
import smtplib
from email.message import EmailMessage

def send_test():
    host = os.environ.get('EMAIL_HOST')
    port = int(os.environ.get('EMAIL_PORT', '0') or 0)
    user = os.environ.get('EMAIL_USER')
    password = os.environ.get('EMAIL_PASS')
    sender = os.environ.get('EMAIL_FROM') or user
    receiver = os.environ.get('EMAIL_TO')
    use_ssl = os.environ.get('EMAIL_USE_SSL', 'false').lower() in ('1', 'true', 'yes')

    if not host or not user or not password or not receiver:
        print('Missing EMAIL_* environment variables. See .env.example')
        return

    msg = EmailMessage()
    msg['Subject'] = 'ETEPro test email'
    msg['From'] = 'sachendrac@gmail.com'
    msg['To'] = 'sachendrac.gmail.com'
    msg.set_content('This is a test email from ETEPro server.')

    try:
        if use_ssl and port:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(host, port, context=context) as server:
                server.login(user, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port or 587) as server:
                server.starttls(context=ssl.create_default_context())
                server.login(user, password)
                server.send_message(msg)
        print('Test email sent to', receiver)
    except Exception as e:
        print('Failed to send test email:', e)

if __name__ == '__main__':
    send_test()
