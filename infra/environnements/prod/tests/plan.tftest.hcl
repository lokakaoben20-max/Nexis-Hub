# Plan complet de l'environnement, hors ligne : le fournisseur Google est
# simulé (mock_provider), aucune ressource n'est lue ni créée et aucun compte
# Google n'est nécessaire. Ce test attrape ce que `terraform validate` ne voit
# pas : une clé de for_each connue seulement après la création, une
# précondition non tenue, un module qui attend un service absent.
# Lancé par la CI (`terraform test` dans infra/environnements/prod).

mock_provider "google" {}

variables {
  projet               = "nexis-prod-essai"
  region               = "africa-south1"
  domaine              = "prod.nexis.example"
  email_alertes        = "alertes@nexis.example"
  compte_facturation   = "000000-000000-000000"
  pool_identite_github = "projects/1/locations/global/workloadIdentityPools/github"
  plages_cloudflare    = { ipv4 = ["173.245.48.0/20"], ipv6 = ["2400:cb00::/32"] }
}

# Premier apply : aucune image publiée, donc aucun service ni Job.
run "avant_la_premiere_image" {
  command = plan

  assert {
    condition     = length(module.services.services) == 0 && length(module.entree) == 0 && length(module.planification) == 0
    error_message = "Sans image : ni service, ni entrée publique, ni tâche planifiée."
  }
}

run "avec_une_image" {
  command = plan

  variables {
    image_initiale = "africa-south1-docker.pkg.dev/nexis-prod-essai/nexis-prod/nexis@sha256:0000000000000000000000000000000000000000000000000000000000000000"
  }

  assert {
    condition     = toset(keys(module.services.services)) == toset(["backend", "api-app", "bot", "miniapp"])
    error_message = "Services attendus : backend, api-app, bot, miniapp."
  }
}

run "avec_le_canal_whatsapp" {
  command = plan

  variables {
    image_initiale = "africa-south1-docker.pkg.dev/nexis-prod-essai/nexis-prod/nexis@sha256:0000000000000000000000000000000000000000000000000000000000000000"
    whatsapp = {
      phone_number_id = "100000000000001"
      numero_public   = "243990000000"
    }
  }

  assert {
    condition     = toset(keys(module.services.services)) == toset(["backend", "api-app", "bot", "miniapp", "whatsapp"])
    error_message = "Canal ouvert : le service whatsapp s'ajoute aux quatre autres."
  }
}
