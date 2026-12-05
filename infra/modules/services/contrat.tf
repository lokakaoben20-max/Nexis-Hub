# Contrat entre le code et l'infrastructure, vérifié à chaque plan.
#
# infra/contrat_config.json est produit par nexis_config.py
# (`python -m nexis_config contrat`, un test garde les deux identiques) : ce
# que chaque processus exige pour démarrer hébergé. Si un service ou un Job
# n'a pas l'une de ces variables, ou ne peut pas lire un secret qu'on lui
# donne, le plan échoue ici, avant tout déploiement, au lieu d'une instance
# qui refuse de démarrer ou d'un secret refusé en pleine nuit.

locals {
  contrat = jsondecode(file("${path.module}/../../contrat_config.json"))

  variables_par_role = {
    for role in keys(local.secrets_par_role) :
    role => toset(concat(keys(local.env_par_role[role]), keys(local.secrets_par_role[role])))
  }

  # Variables exigées par le code et absentes du rôle. Le rôle whatsapp n'est
  # attendu que si le canal est ouvert.
  manques_variables = flatten([
    for role, requises in local.contrat.roles : [
      for variable in requises : "${role} : ${variable}"
      if !contains(lookup(local.variables_par_role, role, toset([])), variable)
    ] if role != "whatsapp" || local.whatsapp_actif
  ])

  # Canal ouvert : l'expéditeur WhatsApp au complet dans chaque rôle qui envoie.
  manques_expediteur = local.whatsapp_actif ? flatten([
    for role in local.contrat.expediteur_whatsapp.roles : [
      for variable in local.contrat.expediteur_whatsapp.variables : "${role} : ${variable}"
      if !contains(local.variables_par_role[role], variable)
    ]
  ]) : []

  # Secrets (variables et fichiers) qu'un rôle reçoit sans avoir le droit de
  # les lire (module identites, lectures_secrets).
  manques_lectures = flatten([
    for role, secrets in local.secrets_par_role : [
      for nom in distinct(concat(values(secrets), [for fichier in values(local.fichiers_par_role[role]) : fichier.secret])) :
      "${role} : ${nom}"
      if !contains(lookup(var.lectures_secrets, nom, []), role)
    ]
  ])

  # Secrets du canal WhatsApp : déclarés et lisibles même canal fermé (les
  # valeurs sont déposées le jour où Meta l'autorise), utilisés une fois ouvert.
  secrets_canal_whatsapp = ["WHATSAPP_APP_SECRET", "WHATSAPP_VERIFY_TOKEN", "WHATSAPP_ACCESS_TOKEN", "WHATSAPP_CALLBACK_KEY", "BACKEND_API_KEY_WHATSAPP"]

  # Inversement, un droit de lecture que plus aucun service n'utilise.
  lectures_inutiles = flatten([
    for nom, roles in var.lectures_secrets : [
      for role in roles : "${nom} : ${role}"
      if contains(keys(local.secrets_par_role), role) && !contains(
        distinct(concat(values(local.secrets_par_role[role]), [for fichier in values(local.fichiers_par_role[role]) : fichier.secret])),
        nom
      )
    ] if local.whatsapp_actif || !contains(local.secrets_canal_whatsapp, nom)
  ])
}

resource "terraform_data" "contrat" {
  lifecycle {
    precondition {
      condition     = length(local.manques_variables) == 0
      error_message = "Variables exigées par nexis_config.py et absentes de l'infrastructure : ${join(", ", local.manques_variables)}."
    }
    precondition {
      condition     = length(local.manques_expediteur) == 0
      error_message = "Canal WhatsApp ouvert, expéditeur incomplet : ${join(", ", local.manques_expediteur)}."
    }
    precondition {
      condition     = length(local.manques_lectures) == 0
      error_message = "Secrets donnés à un rôle qui n'a pas le droit de les lire (module identites) : ${join(", ", local.manques_lectures)}."
    }
    precondition {
      condition     = length(local.lectures_inutiles) == 0
      error_message = "Droits de lecture de secrets inutilisés (moindre privilège) : ${join(", ", local.lectures_inutiles)}."
    }
  }
}
