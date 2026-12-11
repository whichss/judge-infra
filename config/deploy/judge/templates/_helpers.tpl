{{- define "judge.env" -}}
- name: APP_VERSION
  value: {{ .Values.image.tag | quote }}
- name: DATABASE_URL
  valueFrom: { secretKeyRef: { name: {{ .Values.database.secret }}, key: uri } }
- name: VALKEY_URL
  value: {{ .Values.valkeyUrl | quote }}
- name: STREAM
  value: {{ .Values.stream | quote }}
{{- end -}}
{{- define "judge.containerSecurity" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
runAsNonRoot: true
runAsUser: 10001
runAsGroup: 10001
capabilities: { drop: [ALL] }
seccompProfile: { type: RuntimeDefault }
{{- end -}}

{{- define "judge.tolerations" -}}
{{- with .Values.nodeFailureToleration }}
tolerations:
  - { key: node.kubernetes.io/unreachable, operator: Exists, effect: NoExecute, tolerationSeconds: {{ . }} }
  - { key: node.kubernetes.io/not-ready, operator: Exists, effect: NoExecute, tolerationSeconds: {{ . }} }
{{- end }}
{{- end -}}
