// Package config reads the server's settings from the environment.
package config

import (
	"cmp"
	"errors"
	"os"
)

// Config holds what the server needs to start.
type Config struct {
	// Addr is where the HTTP server listens, such as ":8400".
	Addr string
	// DatabaseURL is a PostgreSQL connection string.
	DatabaseURL string
}

// FromEnv reads the settings. DATABASE_URL is required.
func FromEnv() (Config, error) {
	c := Config{
		Addr:        cmp.Or(os.Getenv("ADDR"), ":8400"),
		DatabaseURL: os.Getenv("DATABASE_URL"),
	}
	if c.DatabaseURL == "" {
		return Config{}, errors.New("DATABASE_URL is not set")
	}
	return c, nil
}
