package main

import (
	"crypto/sha256"
	"fmt"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestPaths(t *testing.T) {
	for _, n := range []string{"my-lib", "@team/my-lib"} {
		name, v, ok := parse("/" + n + "/-/my-lib-1.2.3-beta.tgz")
		if !ok || name != n || v != "1.2.3-beta" {
			t.Fatal(n)
		}
	}
	if _, _, ok := parse("/x/-/y-1.2.3.tgz"); ok {
		t.Fatal("mismatched tarball")
	}
}
func TestRewrite(t *testing.T) {
	d := map[string]any{"tarball": "old"}
	rewrite(map[string]any{"versions": map[string]any{"1.2.3": map[string]any{"dist": d}}}, "@team/x", "http://localhost")
	if d["tarball"] != "http://localhost/@team/x/-/x-1.2.3.tgz" {
		t.Fatal(d)
	}
}
func TestClosed(t *testing.T) {
	api := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprint(w, `{"ecosystem":"npm","name":"x","version":"1.0.0","action":"allow","verdict_id":"abc","tarball_sha256":"mismatch"}`)
	}))
	defer api.Close()
	for _, endpoint := range []string{"http://127.0.0.1:1", api.URL} {
		w := httptest.NewRecorder()
		proxy(api.URL, endpoint, "")(w, httptest.NewRequest("GET", "/x/-/x-1.0.0.tgz", nil))
		if w.Code != 403 {
			t.Fatal(w.Code)
		}
	}
}

func TestRejectMalformedVersions(t *testing.T) {
	for _, v := range []string{"1.0.0-01", "1.2.3+abc+xyz", "01.0.0", "1.0.0-beta..3"} {
		if _, _, ok := parse("/x/-/x-" + v + ".tgz"); ok {
			t.Fatal(v)
		}
	}
	if _, _, ok := parse("/x/-/x-1.0.0-rc.1+build.2.tgz"); !ok {
		t.Fatal("valid prerelease")
	}
}

func TestBindVerdictToRequest(t *testing.T) {
	for _, test := range []struct {
		name   string
		status int
	}{{"x", 200}, {"other", 403}} {
		api := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.Method == "POST" {
				fmt.Fprintf(w, `{"ecosystem":"npm","name":%q,"version":"1.0.0","action":"allow","verdict_id":"abc","tarball_sha256":"%x"}`, test.name, sha256.Sum256([]byte("data")))
				return
			}
			fmt.Fprint(w, "data")
		}))
		w := httptest.NewRecorder()
		proxy(api.URL, api.URL, "")(w, httptest.NewRequest("GET", "/x/-/x-1.0.0.tgz", nil))
		api.Close()
		if w.Code != test.status {
			t.Fatalf("%s: %d", test.name, w.Code)
		}
	}
}
