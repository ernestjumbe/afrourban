# Media bucket for user uploads (django-storages, config/settings/production.py). The
# bucket itself is private, so nobody can list it. Two prefixes:
#   media/        what the site shows. Django writes each object with public-read, so its
#                 URL works in the browser without a signature.
#   tmp/uploads/  images exactly as people sent them, straight from the browser. Private,
#                 and deleted by the Celery worker as soon as they are resized.
resource "digitalocean_spaces_bucket" "media" {
  name          = local.spaces_bucket_name
  region        = var.region
  acl           = "private"
  force_destroy = false

  # Recovers an overwritten or deleted object, until the rules below remove its old
  # version. The daily image cleanup deletes every version itself, so an image it removed
  # cannot be recovered.
  versioning {
    enabled = true
  }

  # A safety net for uploads that nobody finished: the app deletes them itself.
  lifecycle_rule {
    id      = "expire-temporary-objects"
    prefix  = "tmp/"
    enabled = true

    expiration {
      days = var.spaces_tmp_expiration_days
    }

    noncurrent_version_expiration {
      days = 1
    }

    abort_incomplete_multipart_upload_days = 1
  }

  # Old versions only. Never add an `expiration` here: it would delete images in use.
  lifecycle_rule {
    id      = "remove-old-media-versions"
    prefix  = "media/"
    enabled = true

    noncurrent_version_expiration {
      days = 30
    }
  }

  lifecycle {
    prevent_destroy = true
  }
}

resource "digitalocean_spaces_bucket_cors_configuration" "media" {
  bucket = digitalocean_spaces_bucket.media.id
  region = var.region

  # POST: the browser sends images here itself, with a form that Django signed. These are
  # the site's own addresses only, never "*".
  cors_rule {
    allowed_methods = ["GET", "HEAD", "POST"]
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
