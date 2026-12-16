package main

import (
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
		fmt.Fprint(w, `{"action":"allow","verdict_id":"abc","tarball_sha256":"mismatch"}`)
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
