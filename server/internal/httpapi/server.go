// Package httpapi answers the requests described in api/openapi.yaml.
package httpapi

import (
	"context"
	"log/slog"
	"net/http"
	"time"
)

// Database is what the API needs from PostgreSQL.
type Database interface {
	Ping(ctx context.Context) error
}

// Server implements the API.
type Server struct {
	DB  Database
	Log *slog.Logger
}

var _ StrictServerInterface = (*Server)(nil)

// Handler routes requests to the API.
func (s *Server) Handler() http.Handler {
	return Handler(NewStrictHandler(s, nil))
}

// GetHealth says whether the database answers within two seconds.
func (s *Server) GetHealth(ctx context.Context, _ GetHealthRequestObject) (GetHealthResponseObject, error) {
	ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
	defer cancel()
	if err := s.DB.Ping(ctx); err != nil {
		s.Log.ErrorContext(ctx, "database unreachable", "err", err)
		return GetHealth503JSONResponse{Database: Unreachable}, nil
	}
	return GetHealth200JSONResponse{Database: Ok}, nil
}
