// Package server only holds the code generator. Run it with go generate ./... after changing
// api/openapi.yaml.
package server

//go:generate go run github.com/oapi-codegen/oapi-codegen/v2/cmd/oapi-codegen@v2.9.0 -config oapi-codegen.yaml ../api/openapi.yaml
