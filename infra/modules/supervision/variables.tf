variable "projet" {
  type = string
}

variable "prefixe" {
  type = string
}

variable "domaine" {
  type = string
}

variable "services" {
  description = "Rôles des services déployés (vide avant le premier déploiement) : une sonde chacun."
  type        = set(string)
}

variable "email_alertes" {
  type = string
}

variable "compte_facturation" {
  description = "Identifiant du compte de facturation (XXXXXX-XXXXXX-XXXXXX)."
  type        = string
}

variable "budget_mensuel_usd" {
  type = number
}
