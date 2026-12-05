output "comptes" {
  description = "Rôle -> adresse du compte de service (backend, api-app, bot, miniapp, whatsapp, taches, migration)."
  value       = { for role, compte in google_service_account.execution : role => compte.email }
}

output "planificateur" {
  value = google_service_account.planificateur.email
}

output "deploiement" {
  value = google_service_account.deploiement.email
}

output "acces_secrets" {
  description = "Secret -> { rôle -> adresse du compte qui peut le lire } (entrée du module secrets)."
  value = {
    for secret, roles in local.lectures_secrets :
    secret => { for role in roles : role => google_service_account.execution[role].email }
  }
}

output "lectures_secrets" {
  description = "Secret -> rôles qui peuvent le lire (vérifié par le module services)."
  value       = local.lectures_secrets
}
