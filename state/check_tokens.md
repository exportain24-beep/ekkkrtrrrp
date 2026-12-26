# check_tokens.md – 2026-12-26 16:58 UTC

Secrets present: BUFFER_API_KEY=yes, ANTHROPIC_API_KEY=yes, CLAUDE_API_KEY=NO, ELEVENLABS_API_KEY=yes, YT_CLIENT_ID=yes, YT_CLIENT_SECRET=yes, YT_REFRESH_TOKEN=yes, FB_PAGE_ID=yes, FB_PAGE_TOKEN=yes, FB_APP_ID=yes, FB_APP_SECRET=yes
YouTube OK: channel 'Eilblick' (UCyVEEma6S1pY1jvuDwIVW1A), longUploads=allowed, subs=44
YouTube scopes: https://www.googleapis.com/auth/youtube.force-ssl https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/youtube.upload
Facebook: me={'id': '1321693931036410', 'name': 'Eilblick', 'category': 'Media/news company', 'followers_count': 76, 'page_id_secret_len': 16}, token={'type': 'SYSTEM_USER', 'is_valid': True, 'expires_at': 0, 'data_access_expires_at': 0, 'scopes': ['read_insights', 'pages_show_list', 'business_management', 'pages_read_engagement', 'pages_manage_metadata', 'pages_read_user_content', 'pages_manage_posts', 'pages_manage_engagement', 'public_profile'], 'app_id': '1152414774124141'}
ElevenLabs voice info: HTTP 200 name='Anna Broadcast Excited & Journalistic '
ElevenLabs OK: test speech generated with eleven_multilingual_v2 (6939 bytes)
Anthropic API FAIL: Anthropic API 400: {"type":"error","error":{"type":"invalid_request_error","message":"Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits."},"request_id":"req_011CiQh8dbPTS2VaxyqGPyzf"}
Buffer OK: twitter 'eilblick' (6aefb0e0e29c69a1719b79c1), tiktok 'eilblick' (6aefb09fe29c69a1719b7304)
