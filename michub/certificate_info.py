"""Public certificate validation and readable metadata for the desktop UI."""
from pathlib import Path
from datetime import datetime,timezone
from cryptography import x509
from cryptography.hazmat.primitives import hashes
import ssl

def certificate_info(path):
 raw=Path(path).read_bytes()
 cert=x509.load_pem_x509_certificate(raw) if b'-----BEGIN CERTIFICATE-----' in raw else x509.load_der_x509_certificate(raw)
 now=datetime.now(timezone.utc)
 if not cert.not_valid_before_utc<=now<=cert.not_valid_after_utc:raise ValueError('Certificate is expired or not yet valid.')
 if not cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca:raise ValueError('Choose the host public CA certificate, not its server certificate.')
 # The sender uses a CA file, so require the same format it can load.
 ssl.create_default_context(cafile=str(path))
 return dict(subject=cert.subject.rfc4514_string(),issuer=cert.issuer.rfc4514_string(),expires=cert.not_valid_after_utc.strftime('%Y-%m-%d'),fingerprint=cert.fingerprint(hashes.SHA256()).hex(':').upper())


def certificate_problem(path):
 if not path:return 'No host certificate selected. In Settings → Advanced, choose the .crt file exported by your host.'
 try:certificate_info(path)
 except FileNotFoundError:return 'The selected certificate file is missing. Choose it again, or ask your host for a fresh export.'
 except PermissionError:return 'Veyra cannot read this certificate. Copy it to Downloads and select it again.'
 except Exception as error:
  if 'expired or not yet valid' in str(error):return 'This certificate is expired or not yet valid. Check your computer’s date, then ask the host for a current certificate.'
  return 'This is not a usable host certificate. Ask your host to export its certificate, then select that .crt file.'
 return None

def certificate_connection_hint(error):
 text=str(error).lower()
 if 'expired' in text:return 'The host certificate has expired. Ask the host for a current certificate and select it in Settings → Advanced.'
 if 'not yet valid' in text:return 'The certificate is not valid yet. Check the date and time on both computers.'
 if 'ip address mismatch' in text or 'hostname mismatch' in text:return 'This certificate does not match the host address. Ask the host to restart Veyra and send a fresh invite.'
 return 'The certificate does not verify this host. Ask the host for a fresh certificate export and select it in Settings → Advanced.'
