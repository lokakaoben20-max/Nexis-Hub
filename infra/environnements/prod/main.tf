# Environnement de production : mêmes modules que le test, avec la haute
# disponibilité partout, des tailles de production et un vrai agrégateur.
# Rien n'est créé tant que Ben n'a pas donné son accord (lot 6), et chaque
# changement passe par l'environnement GitHub `production`, approuvé par Ben.

terraform {
  required_version = ">= 1.9"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 8.10"
    }
  }

  backend "gcs" {
    bucket = "nexis-tfstate-prod"
    prefix = "infra/prod"
  }
}

provider "google" {
  project = var.projet
  region  = var.region
}

variable "projet" {
  description = "Projet Google Cloud de production (dans l'organisation, après l'achat du domaine payant)."
  type        = string
}

variable "region" {
  description = "africa-south1 (Johannesburg) ou europe-west4, selon la mesure depuis Kinshasa."
  type        = string
}

variable "domaine" {
  description = "Domaine de production (domaine payant, à acheter avant l'ouverture)."
  type        = string
}

variable "image_initiale" {
  type    = string
  default = null
}

variable "email_alertes" {
  type = string
}

variable "compte_facturation" {
  type = string
}

variable "pool_identite_github" {
  type = string
}

variable "whatsapp" {
  description = "Canal WhatsApp (voir modules/services) ; null tant que Meta ne l'a pas autorisé."
  type = object({
    phone_number_id = string
    numero_public   = string
  })
  default = null
}

variable "plages_cloudflare" {
  type = object({ ipv4 = list(string), ipv6 = list(string) })
}

locals {
  prefixe    = "nexis-prod"
  etiquettes = { environnement = "prod", projet = "nexis-hub" }
  calendrier = jsondecode(file("${path.module}/../../calendrier.json"))
  deploye    = var.image_initiale != null
}

module "reseau" {
  source  = "../../modules/reseau"
  prefixe = local.prefixe
  region  = var.region
}

module "base" {
  source                 = "../../modules/base"
  prefixe                = local.prefixe
  region                 = var.region
  reseau_id              = module.reseau.reseau_id
  tier                   = "db-custom-2-7680"
  haute_disponibilite    = true
  disque_go              = 50
  jours_pitr             = 7
  protection_suppression = true
  etiquettes             = local.etiquettes
}

module "redis" {
  source              = "../../modules/redis"
  prefixe             = local.prefixe
  region              = var.region
  reseau_id           = module.reseau.reseau_id
  haute_disponibilite = true
  memoire_go          = 2
  etiquettes          = local.etiquettes
}

module "identites" {
  source               = "../../modules/identites"
  projet               = var.projet
  prefixe              = local.prefixe
  pool_identite_github = var.pool_identite_github
  depot_github         = "lokakaoben20-max/Nexis-Hub"
  environnement_github = "production"
}

module "secrets" {
  source              = "../../modules/secrets"
  region              = var.region
  certificat_ca_redis = module.redis.certificat_ca
  acces               = module.identites.acces_secrets
  etiquettes          = local.etiquettes
}

module "services" {
  source = "../../modules/services"

  prefixe            = local.prefixe
  projet             = var.projet
  region             = var.region
  domaine            = var.domaine
  image_initiale     = var.image_initiale
  comptes            = module.identites.comptes
  compte_deploiement = module.identites.deploiement
  secrets            = module.secrets.ids
  lectures_secrets   = module.identites.lectures_secrets
  reseau_id          = module.reseau.reseau_id
  sous_reseau_id     = module.reseau.sous_reseau_id

  app_env          = "production"
  whatsapp         = var.whatsapp
  nom_bot_telegram = "@NexisHubBot"

  reglages_argent = {
    PAYMENT_GATEWAY       = "flexpay" # ou serdipay, choisi par Ben (agrégateurs/)
    COLLECTION_FEE_RATE   = "0.025"
    PAYOUT_FEE_RATE       = "0.02"
    PAYOUT_FEE_FIXED_USD  = "1"
    PAYOUT_FEE_FIXED_CDF  = "2500"
    PAYOUT_MINIMUM_USD    = "5"
    PAYOUT_MINIMUM_CDF    = "12500"
    PAYOUT_AUTO_LIMIT_USD = "100"
    PAYOUT_AUTO_LIMIT_CDF = "250000"
  }

  instances_min_backend  = 2
  instances_min_autres   = 1
  instances_max          = 10
  protection_suppression = true
  etiquettes             = local.etiquettes
}

# L'entrée publique et les tâches planifiées visent les services : elles
# n'existent qu'à partir du deuxième apply, une fois la première image publiée
# dans le registre créé par le premier (infra/README.md).
module "entree" {
  source            = "../../modules/entree"
  count             = local.deploye ? 1 : 0
  prefixe           = local.prefixe
  region            = var.region
  domaine           = var.domaine
  services          = module.services.services
  plages_cloudflare = var.plages_cloudflare
}

module "planification" {
  source               = "../../modules/planification"
  count                = local.deploye ? 1 : 0
  projet               = var.projet
  prefixe              = local.prefixe
  region               = var.region
  region_planificateur = var.region
  job                  = module.services.job_taches
  compte_planificateur = module.identites.planificateur
  calendrier           = local.calendrier
}

module "supervision" {
  source             = "../../modules/supervision"
  projet             = var.projet
  prefixe            = local.prefixe
  domaine            = var.domaine
  services           = toset(keys(module.services.services))
  email_alertes      = var.email_alertes
  compte_facturation = var.compte_facturation
  budget_mensuel_usd = 400
}

output "ip_entree" {
  description = "Vide avant le premier déploiement."
  value       = one(module.entree[*].ip)
}

output "validation_certificat" {
  description = "Vide avant le premier déploiement."
  value       = one(module.entree[*].dns_validation_certificat)
}

output "ip_sortie_agregateur" {
  description = "IP fixe des appels sortants : à déclarer chez l'agrégateur (bac à sable)."
  value       = module.reseau.ip_sortie
}

output "registre_images" {
  value = module.services.registre
}
