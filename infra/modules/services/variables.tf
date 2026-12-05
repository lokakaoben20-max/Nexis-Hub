variable "prefixe" {
  type = string
}

variable "projet" {
  description = "Projet Google Cloud (nom du bucket des fichiers, unique au monde)."
  type        = string
}

variable "region" {
  type = string
}

variable "domaine" {
  description = "Domaine public de l'environnement (sans https://), servi par Cloudflare."
  type        = string
}

variable "image_initiale" {
  description = "Image des premiers services (registre/nom@sha256:...). Vide tant qu'aucune image n'est publiée."
  type        = string
  default     = null
}

variable "comptes" {
  description = "Rôle -> compte de service (sortie `comptes` du module identites)."
  type        = map(string)
}

variable "compte_deploiement" {
  type = string
}

variable "secrets" {
  description = "Nom du secret -> identifiant (sortie `ids` du module secrets)."
  type        = map(string)
}

variable "reseau_id" {
  type = string
}

variable "sous_reseau_id" {
  type = string
}

variable "app_env" {
  description = "APP_ENV des processus : test ou production."
  type        = string
  validation {
    condition     = contains(["test", "production"], var.app_env)
    error_message = "APP_ENV hébergé : test ou production."
  }
}

variable "whatsapp" {
  description = <<-EOT
    Canal WhatsApp de l'environnement, ou null tant qu'il est fermé (Meta
    n'a pas encore validé l'entreprise). Ouvert : service whatsapp, route
    /whatsapp/webhook, expéditeur dans le backend et les tâches, numéro public
    donné à l'API de l'app. Les secrets WHATSAPP_* et BACKEND_API_KEY_WHATSAPP
    doivent alors avoir une valeur dans Secret Manager.
  EOT
  type = object({
    phone_number_id = string # identifiant du numéro chez Meta (pas un secret)
    numero_public   = string # numéro montré aux personnes, chiffres seulement (243...)
  })
  default = null
  validation {
    condition     = var.whatsapp == null ? true : can(regex("^[0-9]{5,20}$", var.whatsapp.phone_number_id)) && can(regex("^[1-9][0-9]{7,14}$", var.whatsapp.numero_public))
    error_message = "WhatsApp : phone_number_id en chiffres, numero_public au format international sans + (243...)."
  }
}

variable "nom_bot_telegram" {
  description = "Nom du bot Telegram de l'environnement (@...)."
  type        = string
}

variable "reglages_argent" {
  description = "PAYMENT_GATEWAY, frais et seuils (voir nexis_config.py). Aucune valeur par défaut : chaque environnement les écrit."
  type        = map(string)
  validation {
    condition = alltrue([
      for nom in [
        "PAYMENT_GATEWAY", "COLLECTION_FEE_RATE", "PAYOUT_FEE_RATE",
        "PAYOUT_FEE_FIXED_USD", "PAYOUT_FEE_FIXED_CDF",
        "PAYOUT_MINIMUM_USD", "PAYOUT_MINIMUM_CDF",
        "PAYOUT_AUTO_LIMIT_USD", "PAYOUT_AUTO_LIMIT_CDF",
      ] : contains(keys(var.reglages_argent), nom)
    ])
    error_message = "Il manque un réglage d'argent (voir nexis_config.py)."
  }
}

variable "instances_min_backend" {
  description = "Instances toujours prêtes du backend et de l'API de l'app (2 en production : deux zones)."
  type        = number
}

variable "instances_min_autres" {
  type = number
}

variable "instances_max" {
  type = number
}

variable "protection_suppression" {
  type = bool
}

variable "etiquettes" {
  type    = map(string)
  default = {}
}

variable "lectures_secrets" {
  description = "Secret -> rôles qui peuvent le lire (sortie `lectures_secrets` du module identites), pour la vérification du contrat."
  type        = map(list(string))
}
