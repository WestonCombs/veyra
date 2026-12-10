from michub.certificate_info import certificate_problem,certificate_connection_hint

def test_missing_and_invalid_certificate_hints(tmp_path):
 assert 'No host certificate' in certificate_problem('')
 assert 'missing' in certificate_problem(tmp_path/'gone.crt')
 bad=tmp_path/'bad.crt';bad.write_text('not a certificate')
 assert 'not a usable' in certificate_problem(bad)

def test_tls_failure_hints_are_short_and_actionable():
 assert 'fresh certificate' in certificate_connection_hint(Exception('certificate signature failure'))
 assert 'expired' in certificate_connection_hint(Exception('certificate has expired'))
 assert 'address' in certificate_connection_hint(Exception('IP address mismatch'))
 assert 'date and time' in certificate_connection_hint(Exception('certificate is not yet valid'))
