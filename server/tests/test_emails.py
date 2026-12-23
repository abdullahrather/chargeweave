import pytest

from chargeweave import emails


@pytest.mark.parametrize("locale", ["en", "de"])
def test_an_invitation_shows_names_as_text(locale: str) -> None:
    name = '<a href="https://bad.example">Click</a> & Co'
    mail = emails.invitation("mira@example.com", locale, name, name, "http://web.test", "abc")
    link = f"http://web.test/{locale}/invitation?token=abc"
    assert name in mail.body
    assert link in mail.body
    assert '<a href="https://bad' not in mail.html
    assert "&lt;a href=&quot;https://bad.example&quot;&gt;Click&lt;/a&gt; &amp; Co" in mail.html
    assert f'<a href="{link}"' in mail.html
    assert f'<html lang="{locale}">' in mail.html
    assert "\\" not in mail.html  # left over from a line break in the template
