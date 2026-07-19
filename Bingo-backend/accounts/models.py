from django.db import models

# No custom database models needed for Guest accounts,
# as they use stateless cryptographically signed tokens.
# Registered accounts can use Django's built-in User model.
