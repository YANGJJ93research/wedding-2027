# 杨俊杰 & 龚媛 · 2027.05.22 婚礼请柬

Migrated from the existing invitation, with all original wedding photos, Chinese and English versions, personalized invitation controls, itinerary, venue and travel guide. No external image/font/script CDN is required. Existing responses are **not** migrated and no data has been fetched from the existing RSVP records.

## Recommended deployment
Use a private GitHub repository as the source of truth. Deploy the complete app to a hosting environment reachable by mainland China guests (e.g. an appropriately configured Tencent Cloud server). Do not rely solely on a `github.io` guest link. Test the eventual URL on a phone in mainland China, including in WeChat, before sharing widely. Use HTTPS and follow the selected hosting service's domain and filing requirements.

```bash
export ADMIN_PASSWORD='REPLACE-WITH-A-UNIQUE-LONG-PASSWORD'
python server.py
# http://127.0.0.1:8000/       invitation (Chinese domestic default)
# http://127.0.0.1:8000/?v=overseas  English invitation
# http://127.0.0.1:8000/?v=local   Chinese local guests
# http://127.0.0.1:8000/?setup=1  link builder
# http://127.0.0.1:8000/admin    private username couple + password
```

For Docker: build with `docker build -t wedding-rsvp .`; run behind an HTTPS reverse proxy with `docker run -d -p 127.0.0.1:8000:8000 --env ADMIN_PASSWORD -v wedding-data:/data wedding-rsvp`. Ensure the persistent volume survives redeployments and is backed up. ADMIN_PASSWORD must be at least 16 characters, kept out of GitHub and shared only with the couple. The administrator can see saved replies and download CSV. The public website has no guest list read endpoint.

## Optional GitHub Pages mirror
A GitHub Pages project can publish the `docs/` directory from the main branch. All images and the travel guide are included. This is a static host and will not save responses until the backend is separately deployed and connected. Set `docs/rsvp-config.js` rsvpEndpoint to the deployed public HTTPS /api/rsvp URL; set the server's RSVP_ALLOWED_ORIGINS to `https://yangjj93ms.github.io` (no trailing slash). The backend returns a receipt ID only after database storage. Never store responses, admin passwords, or secret keys in the repo. If the RSVP service is unavailable, guests can copy their entire reply and message the couple directly. An optional backup Tencent Questionnaire URL may also be configured in rsvp-config.js, once the questionnaire exists.

GitHub Pages can expose the invitation and photos to anyone with internet access. The noindex directive helps reduce search indexing but is not access control. Do not enable public Pages without the couple's approval. The couple should send the mainland hosting URL to Chinese invitees; provide a direct RSVP link or WeChat contact as backup.

## Existing invitations and data
The legacy WorkBuddy invitation and RSVP database are unchanged. Ask the couple before migrating their existing guest data. Once the owner has exported it, review and import it privately, not into GitHub. This package intentionally contains no actual guest responses.
