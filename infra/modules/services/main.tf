# Ce qui fait tourner le code : registre d'images, les services Cloud Run
# (backend, api-app, bot, miniapp, et whatsapp si le canal est ouvert) et
# trois Cloud Run Jobs (migration, taches,
# reglage-webhook). Une seule image pour tout ; le rôle est le premier
# argument (docker/lancer.sh).
#
# Terraform crée les services et les Jobs avec `image_initiale` ; ensuite la
# CI publie chaque nouvelle version (nouvelle révision), d'où `ignore_changes`
# sur l'image. Tant que `image_initiale` est vide, seuls le registre d'images
# et ses droits existent : la première image doit y être publiée avant
# (infra/README.md, « Premier déploiement »).
#
# Exposition : aucun service n'est joignable directement depuis Internet
# (`INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER`). Le public passe par le
# répartiteur de charge (module entree), qui n'accepte que Cloudflare : /api/app/*
# va à l'API de l'app (api-app, une application à part, sans route /api/bot),
# et le backend ne reçoit du public que /api/payments/webhook/*. Le bot et la
# Mini App appellent les routes /api/bot/* du backend par le réseau privé
# (sortie VPC), avec la clé de service du canal Telegram.

locals {
  deploye        = var.image_initiale != null
  whatsapp_actif = var.whatsapp != null
  url_site       = "https://${var.domaine}"

  # Processus qui touchent à l'argent (backend, tâches) : nexis_config refuse
  # de démarrer hors développement s'il manque un de ces réglages.
  # Les admins ne sont pas un réglage : ils sont enregistrés en base
  # (python -m backend.app.admins), plusieurs personnes possibles.
  env_argent = merge(var.reglages_argent, {
    APP_ENV = var.app_env
  })

  secret = var.secrets

  # Le bot lit REDIS_URL, de la forme
  # rediss://:<AUTH>@<hôte>:6378/0?ssl_ca_certs=/secrets/redis/ca.pem
  url_backend = one(module.backend[*].uri)

  # Le bot et le Job qui enregistre son webhook vérifient la même configuration
  # (nexis_config, rôle « bot ») : mêmes variables.
  env_bot = {
    APP_ENV          = var.app_env
    BACKEND_BASE_URL = local.url_backend
    NEXIS_PUBLIC_URL = local.url_site
    BOT_RUN_MODE     = "webhook"
  }
  secrets_bot = {
    BOT_TOKEN                = "BOT_TOKEN"
    BACKEND_API_KEY_TELEGRAM = "BACKEND_API_KEY_TELEGRAM"
    WEBHOOK_SECRET_TOKEN     = "WEBHOOK_SECRET_TOKEN"
    REDIS_URL                = "REDIS_URL"
  }

  redis_ca = {
    "redis-ca" = { secret = "REDIS_CA", dossier = "/secrets/redis", fichier = "ca.pem" }
  }

  # Expéditeur WhatsApp (backend/app/notify_whatsapp.py), tout ou rien : le
  # backend (codes de connexion) et les tâches (file des notifications).
  env_expediteur_whatsapp = local.whatsapp_actif ? {
    WHATSAPP_PHONE_NUMBER_ID = var.whatsapp.phone_number_id
  } : {}
  secrets_expediteur_whatsapp = local.whatsapp_actif ? {
    WHATSAPP_ACCESS_TOKEN = "WHATSAPP_ACCESS_TOKEN"
    WHATSAPP_CALLBACK_KEY = "WHATSAPP_CALLBACK_KEY"
  } : {}

  # Ce que reçoit chaque rôle, en trois parties : variables en clair,
  # secrets (variable -> NOM du secret dans Secret Manager) et fichiers
  # secrets montés. Source unique des services et des Jobs ci-dessous, et de
  # la vérification du contrat (contrat.tf). Les variables en clair du
  # backend sont à part : celles des autres rôles contiennent son adresse.
  env_backend = merge(local.env_argent, { FILES_BUCKET = google_storage_bucket.fichiers.name }, local.env_expediteur_whatsapp)

  env_par_role = merge({
    backend = local.env_backend
    # API de l'application mobile (/api/app/v1, backend/app/public.py). Le
    # numéro WhatsApp seul : le jeton d'envoi de Meta reste au backend.
    "api-app" = merge(
      {
        APP_ENV            = var.app_env
        NEXIS_BOT_USERNAME = var.nom_bot_telegram
      },
      local.whatsapp_actif ? { NEXIS_WHATSAPP_NUMBER = var.whatsapp.numero_public } : {},
    )
    miniapp = {
      APP_ENV          = var.app_env
      BACKEND_BASE_URL = local.url_backend
    }
    bot       = local.env_bot
    migration = { APP_ENV = var.app_env }
    taches    = merge(local.env_argent, local.env_expediteur_whatsapp)
    }, local.whatsapp_actif ? {
    whatsapp = {
      APP_ENV                  = var.app_env
      WHATSAPP_PHONE_NUMBER_ID = var.whatsapp.phone_number_id
      BACKEND_BASE_URL         = local.url_backend
      NEXIS_BOT_USERNAME       = var.nom_bot_telegram
      NEXIS_PUBLIC_URL         = local.url_site
    }
  } : {})

  secrets_par_role = merge({
    backend = merge({
      DATABASE_URL             = "DATABASE_URL"
      BACKEND_API_KEY_TELEGRAM = "BACKEND_API_KEY_TELEGRAM"
      APP_CODE_HMAC_KEY        = "APP_CODE_HMAC_KEY"
      BOT_TOKEN                = "BOT_TOKEN"
      FILES_ENCRYPTION_KEY     = "FILES_ENCRYPTION_KEY"
      PRESENCE_CODE_KEY        = "PRESENCE_CODE_KEY"
      },
      local.secrets_expediteur_whatsapp,
      local.whatsapp_actif ? { BACKEND_API_KEY_WHATSAPP = "BACKEND_API_KEY_WHATSAPP" } : {},
    )
    "api-app" = {
      DATABASE_URL      = "DATABASE_URL"
      APP_CODE_HMAC_KEY = "APP_CODE_HMAC_KEY"
    }
    miniapp = {
      BOT_TOKEN                = "BOT_TOKEN"
      BACKEND_API_KEY_TELEGRAM = "BACKEND_API_KEY_TELEGRAM"
    }
    bot = local.secrets_bot
    # `alembic upgrade head`, avec le compte propriétaire du schéma.
    migration = { DATABASE_URL = "DATABASE_URL_MIGRATION" }
    taches = merge({
      DATABASE_URL = "DATABASE_URL"
      BOT_TOKEN    = "BOT_TOKEN"
    }, local.secrets_expediteur_whatsapp)
    }, local.whatsapp_actif ? {
    whatsapp = {
      WHATSAPP_APP_SECRET      = "WHATSAPP_APP_SECRET"
      WHATSAPP_VERIFY_TOKEN    = "WHATSAPP_VERIFY_TOKEN"
      WHATSAPP_ACCESS_TOKEN    = "WHATSAPP_ACCESS_TOKEN"
      BACKEND_API_KEY_WHATSAPP = "BACKEND_API_KEY_WHATSAPP"
      REDIS_URL                = "REDIS_URL"
    }
  } : {})

  fichiers_par_role = {
    for role in keys(local.secrets_par_role) : role => contains(["bot", "whatsapp"], role) ? local.redis_ca : {}
  }

  # Ce que les services et les Jobs reçoivent vraiment : identifiants des secrets.
  env_secrets = {
    for role, secrets in local.secrets_par_role : role => { for variable, nom in secrets : variable => local.secret[nom] }
  }
  fichiers_secrets = {
    for role, fichiers in local.fichiers_par_role : role => {
      for nom, fichier in fichiers : nom => merge(fichier, { secret = local.secret[fichier.secret] })
    }
  }
}

# --- Fichiers envoyés par les personnes (photos, plus tard pièces) -------------
#
# Contenu déjà chiffré par le backend (AES-256-GCM, FILES_ENCRYPTION_KEY,
# backend/app/fichiers.py) avant d'arriver ici. Le backend écrit par l'API
# JSON avec ifGenerationMatch=0 (jamais par un dossier monté, où le renommage
# n'est pas atomique). Son compte peut créer et lire des objets, jamais les
# remplacer ni les supprimer : remplacer exige le droit de suppression.

resource "google_storage_bucket" "fichiers" {
  #checkov:skip=CKV_GCP_62:Journaux d'usage historiques remplacés par les journaux d'audit « accès aux données » de Cloud Storage (google_project_iam_audit_config.stockage), qui disent qui a lu ou écrit quel objet.
  name                        = "${var.projet}-fichiers"
  location                    = var.region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false
  labels                      = var.etiquettes

  # Une suppression par erreur (console, script) se rattrape : les versions
  # supprimées restent 30 jours.
  versioning {
    enabled = true
  }

  soft_delete_policy {
    retention_duration_seconds = 30 * 24 * 3600
  }

  lifecycle_rule {
    condition {
      days_since_noncurrent_time = 30
      with_state                 = "ARCHIVED"
    }
    action {
      type = "Delete"
    }
  }
}

resource "google_storage_bucket_iam_member" "fichiers_backend" {
  for_each = toset(["roles/storage.objectCreator", "roles/storage.objectViewer"])
  bucket   = google_storage_bucket.fichiers.name
  role     = each.value
  member   = "serviceAccount:${var.comptes["backend"]}"
}

# Qui a lu ou écrit quel fichier : journal d'audit de Cloud Storage.
resource "google_project_iam_audit_config" "stockage" {
  project = var.projet
  service = "storage.googleapis.com"

  audit_log_config {
    log_type = "DATA_READ"
  }

  audit_log_config {
    log_type = "DATA_WRITE"
  }
}

resource "google_artifact_registry_repository" "images" {
  #checkov:skip=CKV_GCP_84:Chiffrement par les clés gérées par Google. Les clés propres (CSEK) ajoutent une gestion de clés sans gain pour un dépôt privé.
  repository_id = var.prefixe
  location      = var.region
  format        = "DOCKER"
  description   = "Images de Nexis Hub : une étiquette par commit, jamais réécrite."
  labels        = var.etiquettes

  docker_config {
    immutable_tags = true
  }
}

resource "google_artifact_registry_repository_iam_member" "deploiement" {
  repository = google_artifact_registry_repository.images.name
  location   = var.region
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${var.compte_deploiement}"
}

# --- Services ------------------------------------------------------------------

module "backend" {
  source = "../service_run"
  count  = local.deploye ? 1 : 0

  nom                    = "${var.prefixe}-backend"
  role                   = "backend"
  region                 = var.region
  image                  = var.image_initiale
  compte                 = var.comptes["backend"]
  reseau_id              = var.reseau_id
  sous_reseau_id         = var.sous_reseau_id
  env                    = local.env_backend
  env_secrets            = local.env_secrets["backend"]
  instances_min          = var.instances_min_backend
  instances_max          = var.instances_max
  protection_suppression = var.protection_suppression
  etiquettes             = var.etiquettes
}

# API de l'application mobile (/api/app/v1, backend/app/public.py). Comme le
# backend, deux instances toujours prêtes en production (deux zones).
module "api_app" {
  source = "../service_run"
  count  = local.deploye ? 1 : 0

  nom                    = "${var.prefixe}-api-app"
  role                   = "api-app"
  region                 = var.region
  image                  = var.image_initiale
  compte                 = var.comptes["api-app"]
  reseau_id              = var.reseau_id
  sous_reseau_id         = var.sous_reseau_id
  env                    = local.env_par_role["api-app"]
  env_secrets            = local.env_secrets["api-app"]
  instances_min          = var.instances_min_backend
  instances_max          = var.instances_max
  protection_suppression = var.protection_suppression
  etiquettes             = var.etiquettes
}

module "miniapp" {
  source = "../service_run"
  count  = local.deploye ? 1 : 0

  nom                    = "${var.prefixe}-miniapp"
  role                   = "miniapp"
  region                 = var.region
  image                  = var.image_initiale
  compte                 = var.comptes["miniapp"]
  reseau_id              = var.reseau_id
  sous_reseau_id         = var.sous_reseau_id
  env                    = local.env_par_role["miniapp"]
  env_secrets            = local.env_secrets["miniapp"]
  instances_min          = var.instances_min_autres
  instances_max          = var.instances_max
  protection_suppression = var.protection_suppression
  etiquettes             = var.etiquettes
}

module "bot" {
  source = "../service_run"
  count  = local.deploye ? 1 : 0

  nom                    = "${var.prefixe}-bot"
  role                   = "bot"
  region                 = var.region
  image                  = var.image_initiale
  compte                 = var.comptes["bot"]
  reseau_id              = var.reseau_id
  sous_reseau_id         = var.sous_reseau_id
  env                    = local.env_par_role["bot"]
  env_secrets            = local.env_secrets["bot"]
  fichiers_secrets       = local.fichiers_secrets["bot"]
  instances_min          = var.instances_min_autres
  instances_max          = var.instances_max
  protection_suppression = var.protection_suppression
  etiquettes             = var.etiquettes
}

# Service WhatsApp (whatsapp_bot/) : webhook de Meta, signé. Publié sous
# /whatsapp/webhook par l'entrée (le service l'écoute sur /webhook).
module "whatsapp" {
  source = "../service_run"
  count  = local.deploye && local.whatsapp_actif ? 1 : 0

  nom                    = "${var.prefixe}-whatsapp"
  role                   = "whatsapp"
  region                 = var.region
  image                  = var.image_initiale
  compte                 = var.comptes["whatsapp"]
  reseau_id              = var.reseau_id
  sous_reseau_id         = var.sous_reseau_id
  env                    = local.env_par_role["whatsapp"]
  env_secrets            = local.env_secrets["whatsapp"]
  fichiers_secrets       = local.fichiers_secrets["whatsapp"]
  instances_min          = var.instances_min_autres
  instances_max          = var.instances_max
  protection_suppression = var.protection_suppression
  etiquettes             = var.etiquettes
}

# --- Jobs ------------------------------------------------------------------------

locals {
  jobs = {
    # `alembic upgrade head`, lancé par la CI avant chaque nouvelle révision.
    migration = {
      compte      = var.comptes["migration"]
      args        = ["migration"]
      env         = local.env_par_role["migration"]
      env_secrets = local.env_secrets["migration"]
      fichiers    = local.fichiers_secrets["migration"]
      timeout     = "600s"
      essais      = 0
    }
    # Une tâche du calendrier ; Cloud Scheduler donne son nom en argument
    # (module planification). Sans argument, le Job affiche le calendrier.
    taches = {
      compte      = var.comptes["taches"]
      args        = ["calendrier"]
      env         = local.env_par_role["taches"]
      env_secrets = local.env_secrets["taches"]
      fichiers    = local.fichiers_secrets["taches"]
      timeout     = "540s"
      # Les tâches sont idempotentes et protégées par un verrou Postgres.
      essais = 1
    }
    # Enregistre le webhook Telegram, lancé par la CI après le déploiement du bot.
    reglage-webhook = {
      compte      = var.comptes["bot"]
      args        = ["webhook-setup"]
      env         = local.env_par_role["bot"]
      env_secrets = local.env_secrets["bot"]
      fichiers    = local.fichiers_secrets["bot"]
      timeout     = "120s"
      essais      = 0
    }
  }
}

resource "google_cloud_run_v2_job" "job" {
  for_each = { for nom, job in local.jobs : nom => job if local.deploye }

  name                = "${var.prefixe}-${each.key}"
  location            = var.region
  deletion_protection = var.protection_suppression
  labels              = var.etiquettes

  template {
    task_count = 1

    template {
      service_account       = each.value.compte
      execution_environment = "EXECUTION_ENVIRONMENT_GEN2"
      timeout               = each.value.timeout
      max_retries           = each.value.essais

      vpc_access {
        network_interfaces {
          network    = var.reseau_id
          subnetwork = var.sous_reseau_id
        }
        egress = "ALL_TRAFFIC"
      }

      containers {
        image = var.image_initiale
        args  = each.value.args

        resources {
          limits = {
            cpu    = "1"
            memory = "512Mi"
          }
        }

        dynamic "env" {
          for_each = each.value.env
          content {
            name  = env.key
            value = env.value
          }
        }

        dynamic "env" {
          for_each = each.value.env_secrets
          content {
            name = env.key
            value_source {
              secret_key_ref {
                secret  = env.value
                version = "latest"
              }
            }
          }
        }

        dynamic "volume_mounts" {
          for_each = each.value.fichiers
          content {
            name       = volume_mounts.key
            mount_path = volume_mounts.value.dossier
          }
        }
      }

      dynamic "volumes" {
        for_each = each.value.fichiers
        content {
          name = volumes.key
          secret {
            secret = volumes.value.secret
            items {
              version = "latest"
              path    = volumes.value.fichier
            }
          }
        }
      }
    }
  }

  lifecycle {
    ignore_changes = [
      template[0].template[0].containers[0].image,
      client,
      client_version,
    ]
  }
}
