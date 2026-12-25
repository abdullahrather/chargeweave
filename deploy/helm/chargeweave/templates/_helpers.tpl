{{- define "chargeweave.labels" -}}
app.kubernetes.io/name: chargeweave
app.kubernetes.io/instance: {{ .root.Release.Name }}
app.kubernetes.io/component: {{ .name }}
{{- end }}

{{- define "chargeweave.tag" -}}
{{ required "Say which release to run, with --set images.tag=…" .Values.images.tag }}
{{- end }}

{{- define "chargeweave.env" -}}
{{- $settings := dict
  "WEB_URL" (printf "https://%s" .Values.domain)
  "ROAMING_URL" (printf "https://api.%s/ocpi" .Values.domain)
  "SCIM_URL" (printf "https://api.%s/scim/v2" .Values.domain)
  "FORWARDED_ALLOW_IPS" .Values.trustedProxies }}
{{- range $name, $value := merge (deepCopy .Values.settings) $settings }}
- name: {{ $name }}
  value: {{ $value | quote }}
{{- end }}
{{- end }}

{{- /* What the containers may do: nothing but run. */ -}}
{{- define "chargeweave.pod" -}}
automountServiceAccountToken: false
securityContext:
  runAsNonRoot: true
  runAsUser: {{ .user }}
  seccompProfile: { type: RuntimeDefault }
{{- end }}

{{- define "chargeweave.container" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: {{ .readOnly }}
capabilities: { drop: [ALL] }
{{- end }}
