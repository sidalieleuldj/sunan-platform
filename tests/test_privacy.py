from sunan import privacy


def test_privacy_request_detection():
    assert privacy.is_privacy_request({"page": "privacy"})
    assert privacy.is_privacy_request({"page": " Privacy "})
    assert not privacy.is_privacy_request({})
    assert not privacy.is_privacy_request({"page": "other"})


def test_contact_from_secrets():
    assert privacy.contact_from({"privacy": {"contact": " a@b.org "}}) == "a@b.org"
    assert privacy.contact_from({}) == ""
    assert privacy.contact_from({"privacy": "not a section"}) == ""


def test_page_url_uses_public_address_from_redirect_uri():
    secrets = {"auth": {"redirect_uri": "https://demo.streamlit.app/oauth2callback"}}
    assert privacy.app_base_url(secrets) == "https://demo.streamlit.app"
    assert privacy.page_url(secrets) == "https://demo.streamlit.app/?page=privacy"
    assert privacy.page_url({}) == "?page=privacy"


def test_texts_mention_contact_and_what_is_stored():
    ar, en = privacy.arabic_text("a@b.org"), privacy.english_text("a@b.org")
    assert "a@b.org" in ar and "a@b.org" in en
    assert "بصمة مشفّرة" in ar and "hash of your email" in en
    assert "a@b.org" not in privacy.arabic_text()
