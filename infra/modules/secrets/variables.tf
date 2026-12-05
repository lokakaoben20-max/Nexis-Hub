variable "region" {
  type = string
}

variable "acces" {
  description = <<-EOT
    Nom du secret -> { rôle -> adresse du compte de service qui peut le lire }.
    Doit contenir REDIS_CA. Les rôles servent de clés : ils sont connus dès le
    plan, alors que les adresses des comptes ne le sont qu'après leur création.
  EOT
  type        = map(map(string))
  validation {
    condition     = contains(keys(var.acces), "REDIS_CA")
    error_message = "Le secret REDIS_CA (certificat de Redis) doit être déclaré."
  }
}

variable "certificat_ca_redis" {
  description = "Certificat public de l'autorité de Redis (sortie du module redis)."
  type        = string
}

variable "etiquettes" {
  type    = map(string)
  default = {}
}
