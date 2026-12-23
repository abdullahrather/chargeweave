#!/bin/bash
# Starts EVerest as a charging station: start.sh <1.6 or 2.0.1> <address> <identity> <password>
# It only fills in settings that every charger has. Nothing of EVerest is changed.
set -euo pipefail
version=$1 address=$2 identity=$3 password=$4
modules=/ext/dist/share/everest/modules

change() { # <file> <jq filter>
  jq --arg address "$address" --arg identity "$identity" --arg password "$password" "$2" "$1" > /tmp/new.json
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
# Built from the files above when it is missing.
rm -f $modules/OCPP201/device_model_storage.db
exec bash /ext/build/run-scripts/run-sil-ocpp201.sh
