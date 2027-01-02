#!/usr/bin/env bash
# Captures des écrans principaux de l'app Android (données fictives).
# Lancé par .github/workflows/apps-natives.yml dans l'émulateur.
set -euo pipefail

mkdir -p captures
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell settings put system time_12_24 24 || true
# Évite que la fenêtre « Pixel Launcher ne répond pas » de l'émulateur masque les captures
adb shell settings put global hide_error_dialogs 1 || true
adb shell am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS > /dev/null || true

shoot() { # nom, apparence (yes = sombre), langue
  adb shell cmd uimode night "$2"
  adb shell am force-stop com.nexishub.app
  adb shell am start -W -n com.nexishub.app/.MainActivity --es capture "$1" --es language "$3" > /dev/null
  sleep 5
  adb exec-out screencap -p > "captures/android-$1-$([ "$2" = yes ] && echo dark || echo light)-$3.png"
}

# Seulement certains écrans (« nom » clair, « nom:dark » sombre), pour aller vite.
if [ -n "${SEULEMENT:-}" ]; then
  for screen in $SEULEMENT; do
    case "$screen" in
      *:dark) shoot "${screen%%:*}" yes fr ;;
      *:ln) shoot "${screen%%:*}" no ln ;;
      *) shoot "$screen" no fr ;;
    esac
  done
  exit 0
fi
for screen in welcome channel link link-expired phone code validated signup signup-photo signup-commune signup-needs home home-cards missions wallet profile profile-switch profile-pass profile-settings services fan fan-search fan-nomatch outgoing kept services-kept services-search; do
  shoot "$screen" no fr
done
for screen in tracking quotes showcase quote-detail pay pending pending-secured pending-failed confirm report mission-done review review-sent dispute decision provider request quote-check job job-code job-onsite job-finished job-released diagnostic-offers diagnostic-pay diagnostic-booked diagnostic-ongoing diagnostic-report diagnostic-propose diagnostic-job diagnostic-job-done diagnostic-findings diagnostic-setting info devices alerts help legal become become-identity become-wrong-side become-verso become-selfie become-review become-passport become-wrong-page become-portfolio portfolio portfolio-locked; do
  shoot "$screen" no fr
done
for screen in protect protect-bio lock security about org-home org-team org-invite org-roles org-numbers org-number-add org-withdraw org-member org-photo org-space-profile org-assign org-accountant org-worker org-intro org-step1 org-rep-verified org-rep-unverified org-docs org-terms org-pending org-correction org-approved; do
  shoot "$screen" no fr
done
# Écrans vides avec leurs illustrations, clair et sombre.
for screen in missions-empty notifications-empty notifications-offline maintenance wallet-maintenance quotes-empty services-nomatch provider-empty help; do
  shoot "$screen" no fr
  shoot "$screen" yes fr
done
shoot org-photo yes en
shoot org-photo no ln
shoot tracking yes fr
shoot home yes fr
shoot fan yes fr
shoot home no ln
shoot welcome no en
shoot quote-check no ln
shoot quote-detail no ln
shoot lock yes fr
ls -la captures
