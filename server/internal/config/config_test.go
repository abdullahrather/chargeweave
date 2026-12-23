package config

import "testing"

func TestFromEnv(t *testing.T) {
	t.Setenv("ADDR", "")
	t.Setenv("DATABASE_URL", "")
	if _, err := FromEnv(); err == nil {
		t.Error("no error without DATABASE_URL")
	}

	t.Setenv("DATABASE_URL", "postgres://localhost/chargeweave")
	c, err := FromEnv()
	if err != nil {
		t.Fatal(err)
	}
	if want := (Config{Addr: ":8400", DatabaseURL: "postgres://localhost/chargeweave"}); c != want {
		t.Errorf("got %+v, want %+v", c, want)
	}

	t.Setenv("ADDR", "127.0.0.1:9000")
	if c, _ := FromEnv(); c.Addr != "127.0.0.1:9000" {
		t.Errorf("Addr = %q, want the one from the environment", c.Addr)
	}
}
