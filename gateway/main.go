// Package main exposes a read-only npm registry with content-bound verdicts.
package main

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net/http"
	"net/url"
	"os"
	"regexp"
	"strings"
	"time"
)

var nameRE = regexp.MustCompile(`^(@[a-z0-9._-]+/)?[a-z0-9_][a-z0-9._-]*$`)
var versionRE = regexp.MustCompile(`^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-([0-9A-Za-z-]*[a-zA-Z-][0-9A-Za-z-]*|0|[1-9][0-9]*)(\.([0-9A-Za-z-]*[a-zA-Z-][0-9A-Za-z-]*|0|[1-9][0-9]*))*)?(\+[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?$`)
var client = &http.Client{Timeout: 60 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}

func parse(path string) (string, string, bool) {
	n, file, ok := strings.Cut(strings.TrimPrefix(path, "/"), "/-/")
	if !ok || !nameRE.MatchString(n) {
		return "", "", false
	}
	prefix := n[strings.LastIndex(n, "/")+1:] + "-"
	v := strings.TrimSuffix(strings.TrimPrefix(file, prefix), ".tgz")
	return n, v, versionRE.MatchString(v) && file == prefix+v+".tgz"
}
func rewrite(doc map[string]any, n, public string) {
	versions, _ := doc["versions"].(map[string]any)
	for v, raw := range versions {
		m, _ := raw.(map[string]any)
		d, _ := m["dist"].(map[string]any)
		if d != nil && versionRE.MatchString(v) {
			d["tarball"] = public + "/" + n + "/-/" + n[strings.LastIndex(n, "/")+1:] + "-" + v + ".tgz"
		} else {
			delete(versions, v)
		}
	}
}
func proxy(up, api, public string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		decision := "deny"
		defer func() { log.Printf("%s %q %s %dms", r.Method, r.URL.Path, decision, time.Since(start).Milliseconds()) }()
		w.Header().Set("Content-Type", "application/json")
		fail := func() { http.Error(w, `{"error":"PackPahra unavailable"}`, 403) }
		if r.Method != "GET" && r.Method != "HEAD" {
			w.WriteHeader(405)
			return
		}
		if r.URL.Path == "/-/ping" {
			fmt.Fprint(w, "{}")
			return
		}
		n := strings.TrimPrefix(r.URL.Path, "/")
		if nameRE.MatchString(n) {
			res, err := client.Get(up + "/" + strings.ReplaceAll(n, "/", "%2f"))
			if err != nil {
				fail()
				return
			}
			defer res.Body.Close()
			if res.StatusCode != 200 {
				w.WriteHeader(res.StatusCode)
				return
			}
			var doc map[string]any
			if json.NewDecoder(io.LimitReader(res.Body, 32<<20)).Decode(&doc) != nil || doc["name"] != n {
				fail()
				return
			}
			rewrite(doc, n, public)
			decision = "metadata"
			json.NewEncoder(w).Encode(doc)
			return
		}
		n, v, ok := parse(r.URL.Path)
		if !ok {
			w.WriteHeader(404)
			return
		}
		req, _ := json.Marshal(map[string]string{"name": n, "version": v, "ecosystem": "npm", "client": "npm-cli"})
		res, err := client.Post(api+"/v1/verdicts", "application/json", strings.NewReader(string(req)))
		if err != nil {
			fail()
			return
		}
		defer res.Body.Close()
		var verdict struct {
			Name      string
			Version   string
			Ecosystem string
			Action    string
			Reasons   []string
			ID        string `json:"verdict_id"`
			Hash      string `json:"tarball_sha256"`
		}
		if res.StatusCode != 200 || json.NewDecoder(res.Body).Decode(&verdict) != nil || verdict.ID == "" || verdict.Name != n || verdict.Version != v || verdict.Ecosystem != "npm" {
			fail()
			return
		}
		w.Header().Set("X-PackPahra-Verdict", verdict.ID)
		if verdict.Action != "allow" {
			decision = verdict.Action
			w.WriteHeader(403)
			json.NewEncoder(w).Encode(map[string]string{"error": "PackPahra " + decision + ": " + strings.Join(verdict.Reasons, "; "), "verdict_id": verdict.ID})
			return
		}
		blob, err := client.Get(up + r.URL.Path)
		if err != nil {
			fail()
			return
		}
		defer blob.Body.Close()
		b, err := io.ReadAll(io.LimitReader(blob.Body, (50<<20)+1))
		if err != nil || len(b) > 50<<20 || blob.StatusCode != 200 || fmt.Sprintf("%x", sha256.Sum256(b)) != verdict.Hash {
			fail()
			return
		}
		decision = "allow"
		w.Header().Set("Content-Type", "application/octet-stream")
		w.Write(b)
	}
}
func main() {
	config := []string{}
	for _, k := range []string{"UPSTREAM_REGISTRY", "VERDICT_URL", "PUBLIC_REGISTRY"} {
		s := strings.TrimRight(os.Getenv(k), "/")
		u, e := url.Parse(s)
		if e != nil || u.Host == "" {
			log.Fatal(k)
		}
		config = append(config, s)
	}
	server := http.Server{Addr: ":8081", Handler: proxy(config[0], config[1], config[2]), ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(server.ListenAndServe())
}
