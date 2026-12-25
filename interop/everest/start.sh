#!/bin/bash
# Starts EVerest as a charging station:
#   start.sh <1.6, 2.0.1, 2.1 or plug-and-charge> <address> <identity> <password>
# It only fills in settings that every charger has. Nothing of EVerest is changed.
set -euo pipefail
version=$1 address=$2 identity=$3 password=$4
modules=/ext/dist/share/everest/modules

change() { # <file> <jq filter>
  jq --arg version "$version" --arg address "$address" --arg identity "$identity" --arg password "$password" "$2" "$1" > /tmp/new.json
  cat /tmp/new.json > "$1"
}

if [ "$version" = 1.6 ]; then
  change $modules/OCPP/config-docker.json '
    .Internal.ChargePointId = $identity
    | .Internal.CentralSystemURI = ($address | sub("^ws://"; "")) + "/"
    | .Security.AuthorizationKey = $password
    | .Core.MeterValueSampleInterval = 5
    | .Core.MeterValuesSampledData =
        "Energy.Active.Import.Register,Power.Active.Import,Current.Import"'
  exec bash /ext/build/run-scripts/run-sil-ocpp.sh
fi
settings=$modules/OCPP201/component_config/standardized
change $settings/InternalCtrlr.json '
  (.properties[] | select(.variable_name == "NetworkConnectionProfiles").attributes[0].value)
    |= (fromjson | .[0].connectionData.ocppCsmsUrl = $address + "/" + $identity | tojson)
  | (.properties[] | select(.variable_name == "ChargePointId").attributes[0].value) = $identity'
change $settings/SecurityCtrlr.json '
  (.properties[] | select(.variable_name == "Identity").attributes[0].value) = $identity
  | (.properties[] | select(.variable_name == "BasicAuthPassword").attributes[0].value) = $password'
change $settings/SampledDataCtrlr.json '
  (.properties[] | select(.variable_name == "TxUpdatedInterval").attributes[0].value) = 5'
# It speaks both, and would take the newer one.
[ "$version" = plug-and-charge ] || change $settings/InternalCtrlr.json '
  (.properties[] | select(.variable_name == "SupportedOcppVersions").attributes[0].value) = "ocpp" + $version'
# Built from the files above when it is missing.
rm -f $modules/OCPP201/device_model_storage.db
[ "$version" = plug-and-charge ] || exec bash /ext/build/run-scripts/run-sil-ocpp201.sh

# What the station writes into its request for a certificate.
change $settings/ISO15118Ctrlr.json '
  (.properties[] | select(.variable_name == "SeccId").attributes[0].value) = "DE*NLL*E1"
  | (.properties[] | select(.variable_name == "CountryName").attributes[0].value) = "DE"
  | (.properties[] | select(.variable_name == "OrganizationName").attributes[0].value) = "Interoperability"
  | (.properties[] | select(.variable_name == "V2GCertificateInstallationEnabled").attributes[0].value) = true'
# The car has its contract already, and doesn't ask the station for one.
sed -i 's/is_cert_install_needed: true/is_cert_install_needed: false/' /ext/source/config/config-sil-ocpp201-pnc.yaml
certs=/ext/dist/etc/everest/certs
awk '/BEGIN/ {n++} {print > ("/tmp/contract" n ".pem")}' /contract/certificate.pem
openssl x509 -in /tmp/contract1.pem -outform DER -out $certs/client/mo/MO_LEAF.der
# It wants two certificates in between. There is only one.
for between in 1 2; do
  openssl x509 -in /tmp/contract2.pem -outform DER -out $certs/ca/mo/MO_SUB_CA$between.der
done
cp /contract/key.pem $certs/client/mo/MO_LEAF.key
: > $certs/client/mo/MO_LEAF_PASSWORD.txt
exec bash /ext/build/run-scripts/run-sil-ocpp201-pnc.sh
