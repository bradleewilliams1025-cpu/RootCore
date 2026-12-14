import email
import email.policy
import email.utils
import imaplib
import smtplib
import ssl


def send(v,text):
    msg=email.message.EmailMessage()
    msg['To'],msg['From'],msg['Subject']=v['Destination'],v['Email'],'RootCore'
    msg.set_content(text)
    with smtplib.SMTP_SSL(v['SMTP host'],465,context=ssl.create_default_context(),timeout=8) as server:
        server.login(v['Email'],v['Password'])
        server.send_message(msg)


def poll(v):
    with imaplib.IMAP4_SSL(v['IMAP host'],ssl_context=ssl.create_default_context(),timeout=8) as box:
        box.login(v['Email'],v['Password'])
        box.select('INBOX',readonly=True)
        for uid in box.uid('search',None,'UNSEEN')[1][0].split()[-12:]:
            raw=box.uid('fetch',uid,'(BODY.PEEK[]<0.65536>)')[1][0][1]
            msg=email.message_from_bytes(raw,policy=email.policy.default)
            sender=email.utils.parseaddr(msg['From'])[1]
            part=msg.get_body(('plain',))
            if part and sender==v['Destination']:
                yield uid.decode(),sender,part.get_content()

