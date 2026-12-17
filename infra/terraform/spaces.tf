# Media bucket for user uploads (django-storages, config/settings/production.py). The
# bucket itself is private, so nobody can list it; Django uploads each object with
# public-read, so its URL works in the browser without a signature.
resource "digitalocean_spaces_bucket" "media" {
  name          = local.spaces_bucket_name
  region        = var.region
  acl           = "private"
  force_destroy = false

  # Recovers an overwritten or deleted upload.
  versioning {
    enabled = true
  }

  # Only scratch objects under tmp/ expire; media/ is never touched.
  lifecycle_rule {
    id      = "expire-temporary-objects"
    prefix  = "tmp/"
    enabled = true

    expiration {
      days = var.spaces_tmp_expiration_days
    }

    abort_incomplete_multipart_upload_days = 1
  }

  lifecycle {
    prevent_destroy = true
  }
}

resource "digitalocean_spaces_bucket_cors_configuration" "media" {
  bucket = digitalocean_spaces_bucket.media.id
  region = var.region

  cors_rule {
    allowed_methods = ["GET", "HEAD"]
    allowed_origins = coalesce(var.spaces_cors_origins, [local.app_url])
    allowed_headers = ["*"]
    max_age_seconds = 3000
  }
}

# Key scoped to this one bucket, for the backend and Celery workers only.
resource "digitalocean_spaces_key" "app" {
  name = "${local.name}-app"

  grant {
    bucket     = digitalocean_spaces_bucket.media.name
    permission = "readwrite"
  }
}
