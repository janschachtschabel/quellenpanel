{{/*
Only what the edu-sharing common lib does not know (names, labels, image prefix and the ingress
NetworkPolicy come from edusharing_common_lib.*).
*/}}

{{/* Tier the role serves at most: public 0, partner 1, team 2. */}}
{{- define "quellenpanel.tier" -}}
{{- index (dict "public" "0" "partner" "1" "team" "2") .Values.config.role | default "?" -}}
{{- end -}}

{{/* Effective log level: global.debug forces DEBUG. */}}
{{- define "quellenpanel.logLevel" -}}
{{- if .Values.global.debug -}}DEBUG{{- else -}}{{ .Values.config.logLevel }}{{- end -}}
{{- end -}}
