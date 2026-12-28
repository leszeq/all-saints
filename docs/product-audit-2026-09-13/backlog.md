# Backlog — 16 priorytetowych epików

Gotowe do przeniesienia do issue trackera. Kolejność odpowiada zależnościom i ryzyku, nie samemu Priority Score. Przy FEATURE-004/037/038 faza 0 obejmuje minimum opisane w planie; późniejsze zakresy nie blokują małych poprawek. Nie utworzono zewnętrznych zgłoszeń.

## FEATURE-005 — Bezpieczne renderowanie JSON-LD

**Goal**

Otwieram treść redakcyjną bez wykonywania wstrzykniętego skryptu.

**Why**

JSON.stringify w script dangerouslySetInnerHTML nie neutralizuje zamknięcia znacznika przez treść rekordu.

**User Story**

**As a** czytelnik publicznego profilu  
**I want** bezpiecznie otwierać profile zawierające treści importowane i redagowane  
**So that** Otwieram treść redakcyjną bez wykonywania wstrzykniętego skryptu.

**Backend**

- [x] API bez zmian.
- [x] walidacja treści pomocnicza nie zastępuje bezpiecznego renderera.

**Database**

- [x] Brak migracji ani masowej zmiany danych.

**Frontend**

- [x] Profil swieci/[slug]: wspólny serializeJsonLd neutralizujący < do sekwencji Unicode.
- [x] zastosować do każdego JSON-LD.
- [x] utrzymać poprawny JSON i odczyt przez parser danych strukturalnych.

**Tests**

- [x] Backend: API i jego kontrakt nie zmieniają się w tym poprawionym rendererze JSON-LD, więc nie dodajemy testów backendowych.
- [x] Frontend: payload zawierający zamknięcie script, Unicode i cudzysłowy.
- [x] E2E na fixture izolowanym: jedno script JSON-LD, parsowalny payload i brak dodatkowego elementu/wykonania.

**Infrastructure**

- [ ] CSP jest dodatkową ochroną FEATURE-038.
- [x] nie uzależniać szybkiego fixu od wdrożenia CSP.

**Definition of Done**

- [x] Serializator poprawnie obsługuje niebezpieczny fragment i zwykłe nazwy.
- [x] JSON po odczycie zachowuje oryginalną wartość.
- [x] żadna ścieżka nie osadza surowego JSON.stringify.

**Dependencies**

Brak.

**Risk**

Niewłaściwe HTML escaping może zepsuć JSON-LD; test parsowania obok testu bezpieczeństwa.

**Priority**

P0; faza 0; Priority Score 60.85. Techniczna: **2/10 (niska)**; dane: **1/10**; utrzymanie: **1/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-001 — Uczciwe statusy jakości i obietnice produktu

**Goal**

Rozumiem zakres danych i funkcji, zanim oprę się na wyniku.

**Why**

Homepage przypisuje wszystkim kartom verified, obiecuje NLP i przypisy do informacji; topbar ma martwe kontrolki.

**User Story**

**As a** czytelnik i redaktor  
**I want** rozpoznawać, co jest opublikowane, opracowane i rzeczywiście zweryfikowane  
**So that** Rozumiem zakres danych i funkcji, zanim oprę się na wyniku.

**Backend**

- [x] W minimum bez nowego endpointu: rozszerzono bezpieczne publiczne podsumowanie profilu.
- [x] Osobne `review_summary` DTO udostępnia source_count i last_reviewed_at z audytu decyzji publikacyjnej dla aktualnej rewizji (legacy: audyt publikacji osoby), zachowując istniejący kształt `quality_summary`.
- [x] Data publikacji jest wyświetlana wyłącznie na podstawie wpisu audytu, a nie samego statusu `published`.
- [x] `/health/info` opisuje wdrożenie (`implemented`, `enabled`, `status`); `features` pozostaje zgodnym wstecz rzutem boolean, a flagi konfiguracyjne są dostępne przez `/api/v1/settings`.

**Database**

- [x] Bez migracji: źródła i data decyzji pochodzą z istniejących danych oraz audit_logs.
- [x] Data publikacji rewizji wskazuje istniejący wpis `audit_logs` powiązany z `revision_id`; nie dodajemy zmiennego pola daty do osoby.

**Frontend**

- [x] apps/web/app/page.tsx i słownik pl: status karty nazywa się „Opublikowany”, a copy metodologii rozdziela publikację od potwierdzenia każdej tezy i nie obiecuje NLP.
- [x] footer: opisuje dostępne materiały i zakres udokumentowania bez deklarowania źródeł dla każdego profilu.
- [x] topbar admin: semantyczny link do listy osób zamiast pustego search, bez nieaktywnego dzwonka. State: brak nowego globalnego store.
- [x] publiczny profil: liczba przypisanych źródeł i warunkowa data publikacji z `review_summary`.

**Tests**

- [x] Backend: kontrakt capability/jakości profilu i `review_summary` sprawdza liczbę źródeł, wersję treści oraz datę z audytu (w tym brak daty bez pasującego wpisu).
- [x] Frontend: test potwierdza warunkową datę publikacji dla danych z/bez recenzji i odrzucenie niepoprawnej daty.
- [x] E2E: opublikowany profil po usunięciu przypisania źródła ma pustą bibliografię i nie pokazuje etykiety „Zweryfikowany”.

**Infrastructure**

- [x] Outbox korzysta z istniejących PostgreSQL, Redis i Celery; nie dodano osobnego brokera ani systemu eventowego. Worker i scheduler działają jako kontenery istniejącej platformy.

**Definition of Done**

- [x] Żaden badge weryfikacji nie wynika wyłącznie ze statusu publikacji; data publikacji jest pokazywana tylko, gdy istnieje pasujący wpis audytu.
- [x] Teksty wyszukiwania opisują indeksowane treści; epoka jest wskazana jako osobny filtr, bez przykładu sugerującego wyszukiwanie semantyczne.
- [x] Przegląd statyczny 129 natywnych przycisków w `apps/web` i `apps/admin`: każdy ma handler, działanie formularza albo semantyczne zamknięcie dialogu; nie znaleziono przycisków bez ścieżki działania.
- [x] Źródła, status publikacji i brak wpisu kalendarzowego mają oddzielne, jednoznaczne opisy; publikacja nie jest nazywana weryfikacją merytoryczną.

**Dependencies**

Brak; uzgodnienie słownika pojęć redakcyjnych.

**Risk**

Utrata pozornego wrażenia kompletności; zaakceptować ją jako poprawę zaufania.

**Priority**

P1; faza 0; Priority Score 57.72. Techniczna: **2/10 (niska)**; dane: **2/10**; utrzymanie: **1/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-002 — Publiczna bibliografia profilu

**Goal**

Mogę odnaleźć materiał stanowiący podstawę opracowania.

**Why**

PersonSource dostępny jest w panelu, ale nie na publicznym profilu.

**User Story**

**As a** czytelnik weryfikujący informację  
**I want** otworzyć bibliografię bezpośrednio z profilu osoby  
**So that** Mogę odnaleźć materiał stanowiący podstawę opracowania.

**Backend**

- [x] Publiczne `GET /api/v1/persons/{id_or_slug}` zwraca stronę przypisań źródeł i agregaty; osobny endpoint źródeł nie jest potrzebny.
- [x] `PublicPersonSourceSchema` jest allowlistą danych bibliograficznych, bez notatek redakcyjnych, cytatów roboczych i ocen źródeł.
- [x] `PersonSourceService` zwraca źródła tylko dla publicznego profilu oraz aktywnych przypisań i rekordów źródłowych. Chroniony `/sources/person-links` pozostaje bez zmian.

**Database**

- [x] Wykorzystano istniejące `Bibliography`, `HistoricalSource` i `PersonSource`.
- [x] Bez nowych tabel; istnieje indeks `person_sources.person_id`.
- [x] Bez migracji schematu.

**Frontend**

- [x] `fetchPersonDetail` pobiera paginowaną bibliografię razem z publicznym profilem; nie dublujemy requestu metodą `fetchPersonSources`.
- [x] Profil pokazuje tytuł, autorów, rok, strony, DOI/URL oraz dane archiwaliów; brak linku online nie ukrywa opisu źródła.
- [x] SSR pobiera profil i źródła wspólnie z publicznego endpointu.
- [x] Jawny pusty stan jest widoczny także wtedy, gdy profil nie ma źródeł.

**Tests**

- [x] Backend: istnieją testy dla profili publicznych/ukrytych, usuniętych przypisań i źródeł oraz wycieku prywatnych pól.
- [x] Frontend E2E: książka bez URL zachowuje opis i komunikat o wydaniu offline; archiwalium pokazuje repozytorium, sygnaturę, datowanie i link do digitalizacji.
- [x] E2E: istniejący przepływ profilu → linku źródła sprawdza obecność odsyłacza w sekcji bibliografii.

**Infrastructure**

- [x] Endpoint profilu nie korzysta z osobnej warstwy cache; treść źródeł pochodzi z aktualnie wybranej rewizji.
- [x] Bez nowych usług.

**Definition of Done**

- [x] Źródła są widoczne na publicznym profilu bez logowania.
- [x] Każda pozycja rozwiązuje się do istniejącego, aktywnego rekordu źródłowego.
- [x] Prywatne metadane nie są serializowane do JSON ani HTML.
- [x] Pozycja bez URL/DOI zachowuje opis bibliograficzny i wyjaśnienie, jak odszukać wydanie offline.

**Dependencies**

001 dla terminologii; 004 dla docelowej spójności wersji.

**Risk**

Wycieki notes i pokazanie źródła jako potwierdzenia wszystkich zdań.

**Priority**

P1; faza 1; Priority Score 57.37. Techniczna: **3/10 (niska)**; dane: **3/10**; utrzymanie: **2/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-003 — Źródłowa bramka publikacji

**Goal**

Publikuję wyłącznie profil spełniający jawne minimum redakcyjne.

**Why**

Publikacja wymaga tekstów i licencji, ale nie wymaga źródła; can_publish ma odrębną listę blockerów.

**User Story**

**As a** recenzent  
**I want** sprawdzić wymagane źródła przed dopuszczeniem treści do publikacji  
**So that** Publikuję wyłącznie profil spełniający jawne minimum redakcyjne.

**Backend**

- [x] Wydzielić PublicationPolicy używaną przez EditorialWorkflowService i EditorialQualityPolicy.
- [x] sprawdzać aktywne źródło oraz treść/licencję.
- [x] POST /editorial/queue/{id}/transition zwraca typed blockers. Weryfikować także alternatywne ścieżki import/AI.
- [x] permission review/publish zgodnie z istniejącą macierzą.

**Database**

- [x] Migracja `0031_publication_exceptions` tworzy tabelę wyjątków powiązaną z rewizją, zatwierdzającym i terminem.
- [x] Dynamiczny raport liczby profili bez aktywnych źródeł oraz kompletna lista naprawcza; liczba nie jest utrwalona na historycznym poziomie 34.
- [x] `PublicationException(revision_id, reason, approver_id, expires_at, consumed_at)` z FK i indeksem otwartych wyjątków; wyjątek dotyczy jednej rewizji, działa jednorazowo i nie wycofuje automatycznie opublikowanego legacy.

**Frontend**

- [x] Kolejka i panel szczegółów: ten sam zestaw typed blockerów, odnośnik do sekcji Źródła.
- [x] React Query invalidation quality/person po przypisaniu — edytor źródeł unieważnia `person/{id}` i `editorial`.

**Tests**

- [x] Backend: publikacja bez aktywnego źródła odrzucona.
- [x] usunięty link nie spełnia bramki.
- [x] Import nadpisujący i akceptacja AI respektują wspólny guard dla profilu opublikowanego.
- [x] Frontend: can_publish i API zgodne.
- [x] Publikacja rewizji korzysta z tej samej bramki i odrzuca nieaktywne/usunięte źródła oraz niepełny payload.
- [x] E2E: draft→source→review→published; opublikowany profil pokazuje książkę bez URL i archiwalium.

**Infrastructure**

- [x] Brak nowych usług.

**Definition of Done**

- [x] Jedna polityka dla badge, kolejki i API.
- [x] Legacy ma kompletną listę naprawczą z bezpośrednim przejściem do edycji źródeł; właściciel kolejki: redakcja merytoryczna.
- [x] Wyjątek wymaga uzasadnienia, osoby zatwierdzającej i terminu; może obejść wyłącznie blocker braku źródła.
- [x] test nie pozwala ominąć bramki alternatywną mutacją.

**Dependencies**

001, 002; przed 004 ustalić politykę bieżącej edycji.

**Risk**

Formalne dodanie dowolnego linku zamiast merytorycznej recenzji.

**Priority**

P1; faza 0; Priority Score 48.09. Techniczna: **4/10 (średnia)**; dane: **5/10**; utrzymanie: **3/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-004 — Izolowane rewizje opublikowanych treści

**Goal**

Przygotowuję poprawki bez zmiany przeczytanej już wersji publicznej.

**Why**

PATCH treści osoby published może zmienić live bez ponownej recenzji; tłumaczenia wymagają draft całej osoby.

**User Story**

**As a** redaktor aktualizujący publiczny profil  
**I want** przygotować i zrecenzować nową wersję bez modyfikowania wersji publicznej  
**So that** Przygotowuję poprawki bez zmiany przeczytanej już wersji publicznej.

**Backend**

- [x] Minimum: wszystkie publiczne mutacje published przechodzą przez guard i audyt; wewnętrzne sugestie AI są sprawdzane po wersji, serializowane blokadą wiersza i audytowane bez zmiany publicznej wersji. Publiczny RevisionService/projekcja obsługują scalarne i obecnie typowane sekcje.
- [x] Pierwszy etap RevisionService: `POST /persons/{id}/revisions` tworzy trwały snapshot draftu z `base_version` i nie zmienia danych live.
- [x] RevisionCommand z `expected_version` dla rozpoczęcia rewizji.
- [x] `PATCH /revisions/{id}` aktualizuje walidowane pola profilu w draftcie, zwiększa wersję rewizji i zapisuje audyt.
- [x] `POST /revisions/{id}/submit` i `POST /revisions/{id}/publish` egzekwują kolejno uprawnienia `persons:submit` i `persons:review`.
- [x] `POST /revisions/{id}/return` zwraca rewizję do draftu z obowiązkowym komentarzem, a `POST /revisions/{id}/reject` zachowuje odrzucony snapshot.
- [x] `PATCH /revisions/{id}` obsługuje również aliasy, patronaty, avatar oraz dane beatyfikacji i kanonizacji; zmiany relacji pozostają w draftcie i są synchronizowane dopiero przy publikacji.
- [x] public detail i katalog nakładają scalarne pola z `published_revision_id` z fallbackiem legacy, a publiczne cytowania źródeł, członkostwa zakonów, aliasy, patronaty, uznanie, avatar/media i nazwy używane w wyszukiwaniu czytają odpowiednie sekcje snapshotu; wyszukiwanie aliasów i patronatów, filtry scalarne, grupy patronatu i zakonu oraz facet counts respektują tę samą granicę.
- [x] Publiczny endpoint plików avatara zwraca tylko obraz wybrany jako aktywny portret opublikowanego profilu; podgląd plików roboczych wymaga uprawnienia `images:read` i nie jest współdzielony przez cache.
- [x] `GET /persons/{id}/revisions/active` zwraca najnowszy draft lub rewizję w recenzji; rozpoczęcie kolejnego draftu jest blokowane, gdy rewizja jest już aktywna.
- [x] `GET /persons/{id}/revisions/history` udostępnia opublikowane źródła rollbacku; `POST /revisions/{id}/rollback` tworzy nowy, audytowany draft na podstawie wskazanej rewizji, z bieżącym `base_version` i bez zmiany publicznego profilu.

**Database**

- [x] PublicationRevision(id,person_id,revision_number,status,payload,base_revision_id,author_id,created_at) oraz migracja `0027_publication_revisions`.
- [x] Nullable `Person.published_revision_id` FK i indeks dodane w migracji `0028_published_revision_pointer`; publikacja rewizji ustawia wskaźnik, a starsza bezpośrednia edycja profilu go czyści.
- [x] UNIQUE(person_id,revision_number), indeks kolejki i blokada jednego aktywnego draftu na poziomie serwisu.
- [x] migracja `0029_backfill_published_revision_pointer` tworzy idempotentną pierwszą rewizję scalarnej projekcji dla opublikowanych rekordów bez historii; test sprawdza ponowne wykonanie. Publiczna projekcja źródeł korzysta z payloadu, ale typed relacje rewizji dla źródeł pozostają otwarte.
- [x] Payload korzysta z istniejącego `_snapshot_schema_version` serializera osoby.

**Frontend**

- [x] EditPersonClient: opublikowany profil zapisuje zmiany do izolowanego draftu, wznawia aktywny draft po ponownym wejściu i pokazuje ostrzeżenie o izolacji zapisu.
- [x] ostrzeżenie o wersji bazowej i pełna obsługa konfliktu 409 w formularzu.
- [x] podgląd i diff.
- [x] stan RHF lokalny, React Query według `person-revision/{personId}`; źródła, zakony i kalendarz pozostają poza zapisem rewizji do czasu osobnej projekcji.
- [x] UI 409 nie kasuje wpisanych zmian.

**Tests**

- [x] Backend: publiczne read nie zmienia się po zapisie draftu.
- [x] `PersonService.update_person` blokuje zapis profilu `published` bez jawnego zezwolenia po odświeżeniu statusu na granicy serwisu.
- [x] `CalendarService` blokuje tworzenie, edycję i usuwanie przypisań kalendarzowych osoby `published` bez `persons:publish`.
- [x] Zatwierdzenie przypisania patronatu do osoby `published` wymaga `persons:publish`; przypisania oczekujące pozostają pracą redakcyjną.
- [x] Utworzenie rewizji zapisuje snapshot i audyt bez modyfikowania aktywnego `Person`.
- [x] Edycja draftu ma optimistic locking po `PublicationRevision.version`; konflikt zwraca szczegółowy kod i wersje.
- [x] Publikacja sprawdza `base_version`, aktualizuje scalarne pola `Person` oraz obsługiwane relacje atomowo i zapisuje audyt publikacji rewizji.
- [x] Decyzje recenzenta mają optimistic locking, wymagają komentarza i zapisują zmianę statusu w audycie.
- [x] Odczyt aktywnego draftu oraz rewizji w recenzji ma test regresyjny; formularz nie synchronizuje w tym trybie wpisu kalendarzowego ani relacji źródeł/zakonów z live.
- [x] wszystkie write paths respektują granicę; usunięcie i przywrócenie opublikowanego profilu wymagają `persons:publish`.
- [x] Frontend: konflikt zachowuje formularz i pokazuje porównanie wartości lokalnych z aktualnym snapshotem.
- [x] E2E: dwie osoby edytują, tylko jedna publikuje zatwierdzoną rewizję.

**Infrastructure**

- [x] Po publikacji invalidacja cache: endpoint publikacji rewizji czyści przestrzeń Redis `saints:calendar:*` po udanej publikacji; awaria Redis pozostaje fail-open, a TTL ogranicza ewentualne dane nieaktualne.
- [x] Outbox dla projekcji publicznego indeksu: publikacja rewizji, publikacja legacy, zmiana publicznego sluga, soft-delete i restore zapisują zdarzenie w tej samej transakcji; Celery worker ponawia invalidację tagu sitemapy aż web potwierdzi odświeżenie. Dostarczenie jest at-least-once, a invalidacja idempotentna.

**Definition of Done**

- [x] Publiczny profil wskazuje jednoznaczną wersję snapshotu rewizji albo bazowej wersji legacy; cytowanie prowadzi do widocznego identyfikatora, a dotychczasowe kotwice `#wersja-N` zachowują działanie.
- [x] draft nie przecieka w źródłach, mediach ani search: publiczne źródła i search korzystają z wybranej rewizji, a pliki niepowiązane z opublikowanym portretem są dostępne tylko przez chroniony podgląd redakcyjny.
- [x] publikacja atomowa: zmiana Person, synchronizowane relacje, wskaźnik rewizji, status rewizji i audyt są w jednej transakcji SQLAlchemy, commitowanej przez zależność DB po poprawnym zakończeniu requestu.
- [x] rollback tworzy nową rewizję draft z nowym numerem i bieżącą wersją bazową; publiczny profil zmienia się dopiero po zwykłej recenzji i publikacji.
- [x] legacy response zachowany w okresie migracji: dotychczasowe pola i fallback live pozostają, a `review_summary.content_version` jest opcjonalnym polem addytywnym.

**Dependencies**

003 i przegląd wszystkich serwisów zapisujących Person.

**Risk**

Największe ryzyko regresji modelu; najpierw mała blokada, następnie migracja rewizji z shadow reads.

**Priority**

P0; faza 0; Priority Score 37.39. Techniczna: **8/10 (wysoka)**; dane: **6/10**; utrzymanie: **5/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-006 — SEO i cykl życia adresów

**Goal**

Trafiam do jednej aktualnej, indeksowalnej strony tematu.

**Why**

Brak kompletnego canonical/sitemap/robots; profil może działać pod slug i UUID.

**User Story**

**As a** osoba trafiająca z wyszukiwarki  
**I want** trafiać z wyszukiwarki na trwały i jednoznaczny adres profilu  
**So that** Trafiam do jednej aktualnej, indeksowalnej strony tematu.

**Backend**

- [x] GET /public-index/persons?cursor z lekkim PublicIndexItem(id,slug,updated_at,indexable).
- [x] tylko published. Obsługa aliasu sluga/redirect target.
- [x] nie używać pełnych biografii do sitemap.

**Database**

- [x] V1 bez nowych tabel dla samego indeksu publicznego.
- [x] v2 PersonSlugRedirect(old_slug UNIQUE,person_id,created_at), FK i indeks.
- [x] migration/backfill tylko przy udokumentowanej zmianie sluga.

**Frontend**

- [x] web metadataBase z env.
- [x] canonical i OG.
- [x] sitemap.ts / robots.ts.
- [x] 301 UUID/old_slug (API przekierowuje do kanonicznego sluga; frontend domyka adres kanoniczny).
- [x] BreadcrumbList.
- [x] noindex wyników wyszukiwania, filtrów i paginacji.
- [x] polityka indeksowania stron tematycznych: strony bazowe i profile pojęć są indeksowalne, a warianty katalogów oraz paginacji są tylko do śledzenia.
- [x] state URL: filtry, paginacja i reset katalogu świętych zachowują stan w adresie i są odtwarzalne przez link/back-forward.

**Tests**

- [x] Backend: brak draftów w indeksie.
- [x] Frontend: absolutne canonical/OG.
- [x] E2E crawler fixture: robots, sitemap, canonical profilu i wejście przez UUID są sprawdzane na publicznym fixture.
- [x] E2E lifecycle: publikacja i usunięcie odświeżają dynamiczną sitemapę bez pętli redirectów.

**Infrastructure**

- [x] Cache sitemap: dane sitemapy są cache’owane przez Next na godzinę i natychmiast invalidowane przez outbox; lokalny development ma 5-sekundowy fallback TTL, gdy worker nie jest uruchomiony. Shardowanie pozostaje opcjonalne.
- [x] domena produkcyjna z konfiguracji: `NEXT_PUBLIC_SITE_URL` zasila metadataBase, canonical, robots i sitemap; jest udokumentowana w `.env.example` i przekazywana jako argument produkcyjnego builda z `PUBLIC_WEB_ORIGIN`.

**Definition of Done**

- [x] Jedno kanoniczne URL na profil: publiczna strona emituje self-canonical po slugu, a UUID przekierowuje do tego adresu; potwierdzają to test E2E crawlera i test API.
- [x] Sitemap zawiera statyczne strony bazowe oraz profile osób z niepustym streszczeniem/biografią w języku podstawowym lub aktywnym tłumaczeniu; profile bez tekstu oraz puste strony zakonów są pomijane. Reguła nie używa arbitralnego progu liczby znaków.
- [x] zmiana sluga zachowuje wejścia: zapisuje się trwały redirect starego sluga, potwierdzony testem integracyjnym.
- [x] polityka faset opisana i testowana: strony bazowe katalogów są indeksowalne, a parametry wyszukiwania, filtrów i paginacji mają `noindex, follow`; reguła ma testy jednostkowe.

**Dependencies**

005, 002; pełna invalidacja zależy od 004.

**Risk**

Thin content i crawl explosion przy zbyt szerokim indeksowaniu faset.

**Priority**

P1; faza 1; Priority Score 48.60. Techniczna: **5/10 (średnia)**; dane: **3/10**; utrzymanie: **3/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-009 — Profil jako centrum odpowiedzi i eksploracji

**Goal**

Docieram do właściwej sekcji i przechodzę do powiązanego kontekstu.

**Why**

Długie aliasy i teksty utrudniają znalezienie daty, wspomnienia lub źródła.

**User Story**

**As a** czytelnik długiej biografii  
**I want** szybko przejść do właściwej sekcji profilu i powiązanego tematu  
**So that** Docieram do właściwej sekcji i przechodzę do powiązanego kontekstu.

**Backend**

- [x] PersonPublicProfileSchema z lekkimi sekcjami i quality/source summary.
- [x] agregację rozszerzać przez public query, bez surowych ORM relacji w payloadzie.
- [x] v1 używa istniejących danych.

**Database**

- [x] V1 brak migracji.
- [ ] późniejsza struktura bloków biografii związana z 016 i rewizją. Nie przepisywać wszystkich biografii tylko dla TOC.

**Frontend**

- [x] web/swieci/[slug]: TableOfContents, FactsPanel, SourcesSection, collapsible aliases i przycisk cytowania.
- [x] web/swieci/[slug]: linki do kalendarza i zakonu.
- [x] web/swieci/[slug]: bezpieczne renderowanie Markdown w streszczeniu i biografii; katalogowe skróty usuwają znaczniki Markdown.
- [x] SSR z małą wyspą client dla cytowania.
- [x] stan anchor w URL.

**Tests**

- [x] Backend: zgodność pól i widoczności.
- [x] Frontend/E2E: każdy anchor w TOC wskazuje wyrenderowaną, niepustą sekcję.
- [x] E2E mobile: przejście do źródeł w dwóch tapnięciach, powrót do katalogu zachowuje search i typ.

**Infrastructure**

- [x] Brak nowej infrastruktury; zachowanie korzysta z istniejących tras Next.

**Definition of Done**

- [x] Najważniejsze fakty widoczne wcześniej niż pełna lista aliasów.
- [x] TOC działa klawiaturą.
- [x] cytowany profil ma ID wersji.
- [x] brak udawanych pustych sekcji mapy/grafu.

**Dependencies**

002, 010, 012; 018 dla related.

**Stan implementacji (2026-10-20)**

Publiczny profil zwraca `PersonPublicProfileSchema` z bezpiecznym podsumowaniem
udokumentowanych sekcji i źródeł, bez publikowania pól redakcyjnych. Strona
`/swieci/[slug]` ma warunkowy spis treści, panel faktów przed aliasami,
zwijane aliasy, anchorowe sekcje oraz przycisk cytowania z ID wersji. Puste
sekcje modlitwy, ikonografii i bibliografii nie są renderowane. Profil linkuje
do aktywnych stałych wspomnień w kalendarzu i do zakonów. Pozostają testy
frontendowe i scenariusz E2E mobile.

**Risk**

Rozbudowanie profilu do dashboardu; mierzyć czas znalezienia odpowiedzi.

**Priority**

P1; faza 1; Priority Score 52.07. Techniczna: **4/10 (średnia)**; dane: **3/10**; utrzymanie: **3/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-007 — Fasety relacyjne i precyzyjne filtry

**Goal**

Znajduję dokładnie określoną grupę i rozumiem znaczenie filtrów.

**Why**

Portal nie obsługuje kraju, zakonu, zawodu, dokładnego wieku ani męczeństwa jako pełnego przecięcia.

**User Story**

**As a** czytelnik szukający określonej grupy osób  
**I want** łączyć kryteria zakonu, dat, miejsca i patronatu  
**So that** Znajduję dokładnie określoną grupę i rozumiem znaczenie filtrów.

**Backend**

- [x] Rozszerzyć PersonQueryService i GET /persons o order_id, occupation_id, nationality_id oraz zakres dat po 015.
- [x] GET /persons/facets lub osobny search router z FacetCountsSchema. Country filter rozbić na typed geography.
- [x] zapytania EXISTS, whitelist enum, published_only.

**Database**

- [x] Wykorzystać PersonOrder/PersonOccupation i kraje.
- [x] indeksy FK po obu stronach relacji.
- [ ] nowe role miejsca zależą od 017, martyrdom od 015.
- [x] brak fikcyjnego backfillu z tekstu.

**Frontend**

- [x] web/swieci: URL jako źródło filtrów, FacetPanel, licznik, chips remove.
- [x] select kraj z precyzyjną nazwą już w v1.
- [x] mobile drawer.
- [x] stabilny back/forward.

**Tests**

- [x] Backend: OR wewnątrz/AND między fasetami, właściwe counts bez draftów.
- [x] Frontend: normalizacja page/URL, reset.
- [x] E2E: dominikanie+okres, patronat+zawód, 0 results.

**Infrastructure**

- [x] Bez nowego silnika wyszukiwania.

**Definition of Done**

- [x] Każda faseta ma opis semantyki.
- [x] counts zgodne z wynikami i zasadą self-excluding jeśli zastosowana.
- [x] filtr nie zwraca osoby wyłącznie na podstawie słowa w biografii.

**Dependencies**

008 benchmark; 014/015/017 dla pełnego zestawu, obecne order/country dostępne wcześniej.

**Risk**

Niekompletne dane dają pozornie kompletną listę; pokazać zakres opracowania.

**Priority**

P1; faza 1; Priority Score 42.69. Techniczna: **6/10 (średnia)**; dane: **6/10**; utrzymanie: **4/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-008 — Benchmark i jakość rankingu wyszukiwania

**Goal**

Poprawna osoba znajduje się wysoko również przy aliasie i literówce.

**Why**

Dobre mechanizmy SQL nie mają produktu jakościowego mierzonego na realnych pytaniach.

**User Story**

**As a** czytelnik wpisujący nazwę lub temat  
**I want** znaleźć poprawną osobę pomimo aliasu, odmiany lub literówki  
**So that** Poprawna osoba znajduje się wysoko również przy aliasie i literówce.

**Backend**

- [x] Wydzielić SearchPolicy w istniejącym PersonQueryService.
- [x] exact canonical/alias boost, tie-breaker ID, reason code w SearchHitSchema.
- [x] API GET /persons zachować kompatybilne.
- [x] kontrolować krótkie zapytania i max długość.

**Database**

- [x] Zachować FTS/trigram indeksy z migracji 0010/0016/0018.
- [x] modyfikować dopiero po EXPLAIN.
- [x] gold queries i expected IDs jako wersjonowane fixture, nie tabela produkcyjna.

**Frontend**

- [x] Komunikat powodów dopasowania, wyróżnienie dopasowanego aliasu.
- [x] zero-results z przykładami i linkiem do korekty.
- [x] nie generować odpowiedzi NLP.

**Tests**

- [x] Backend: ranking exact/alias/transliteration/typo i polskie formy.
- [x] Frontend: bezpieczne highlight, puste wyniki.
- [ ] E2E: realny query set + ręczna ocena MRR/nDCG przed/po.

**Infrastructure**

- [x] Powtarzalny benchmark offline w CI lub release check.
- [x] brak nowej usługi.

**Stan implementacji (2026-10-20)**

Starter fixture `apps/backend/data/search/search_gold_v1.json` zawiera 100
przypadków z opublikowanych slugów. Evaluator raportuje top-k, MRR@10,
nDCG@10 i puste wyniki; `make search-benchmark SEARCH_RESULTS=...` uruchamia
go/no-go. Ręczna ocena pytań i zapis baseline'u pozostają wymagane przed
traktowaniem progów jako release gate. W katalogu wynik wyszukiwania zawiera
też opcjonalne `search_match`; UI bezpiecznie wyróżnia dopasowaną nazwę i
prowadzi z pustego wyniku do przykładów albo korekty zapytania. Automatyczny
baseline z lokalnej bazy jest zapisany w
`apps/backend/data/search/search_gold_v1_baseline.json`.

**Zrealizowany przyrost (28 grudnia 2026)**

Zakresy podświetlenia wydzielono do czystej funkcji obsługującej polskie znaki,
wielokrotne trafienia i offsets UTF-16. Renderowanie używa tekstowych dzieci
React, a test SSR potwierdza escapowanie niezaufanego tekstu zamiast wykonania
HTML. Scenariusz pustego wyszukiwania w E2E pokazuje przykłady i pozwala
wyczyścić zapytanie. Publiczna ścieżka katalogu pozostaje deterministycznym
wyszukiwaniem SQL; nie generuje odpowiedzi NLP. Zachowano indeksy FTS/trigram z
migracji 0010/0016/0018; istniejący artefakt EXPLAIN katalogu pozostaje punktem
odniesienia i w tym przyroście nie zmieniano indeksów.

Lokalny świeży przebieg 100 zapytań dał top-5 **0,95**, MRR@10 **0,95**,
nDCG@10 **0,95** i zero-results **0,00**. Pięć niezaliczonych zapytań dotyczy
Faustyny Kowalskiej: fixture oczekuje sluga `sw-faustyna-kowalska`, który w
lokalnej bazie jest miękko usunięty; aktywny profil `sw-faustyna-kowalska-1`
o tej samej nazwie zajmuje pierwszą pozycję. Fixture pozostaje bez zmian do
uzgodnienia kanonicznej tożsamości rekordu. Ręczna ocena query setu i brak
regresji exact-name pozostają otwarte.

**Definition of Done**

- [x] 100–200 ocenionych pytań, udokumentowany baseline.
- [ ] brak regresji exact-name.
- [x] ustalony próg task success/top5.
- [x] wyniki z powodami, bez nieopublikowanych danych.

**Dependencies**

013 dla realnych klas zapytań; można rozpocząć wywiadami.

**Risk**

Optymalizacja pod małą próbkę; rozdzielić zestaw do strojenia i walidacji.

**Priority**

P1; faza 1; Priority Score 46.76. Techniczna: **5/10 (średnia)**; dane: **4/10**; utrzymanie: **3/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-010 — Wspomnienia osoby i jawne pokrycie kalendarza

**Goal**

Wiem, w jakim kalendarzu i zakresie występuje wpis.

**Why**

Osoba nie ma publicznej listy swoich obchodów; pusty dzień i niepełny katalog mogą być mylone z brakiem obchodu.

**User Story**

**As a** czytelnik sprawdzający datę wspomnienia  
**I want** sprawdzić wspomnienie osoby wraz z kalendarzem i zakresem opracowania  
**So that** Wiem, w jakim kalendarzu i zakresie występuje wpis.

**Backend**

- [x] GET /persons/{id}/commemorations jako public query.
- [x] CalendarCoverageSchema w /calendar/calendars lub osobnym endpointcie: coverage_status, fixed_only, edition/description.
- [x] filtrować published i active. Nie otwierać surowego editorial entries endpointu.

**Database**

- [x] Wykorzystać Feast/LiturgicalCalendar.
- [x] początkowo metadane opisowe zakresu.
- [x] jeśli utrwalane, coverage_status i coverage_note, nie procent oparty tylko na liczbie wpisów.

**Frontend**

- [x] Profil: tabela wspomnień według kalendarzy.
- [x] dzień/miesiąc: nazwa zakresu i empty state „brak opracowanych wpisów”.
- [x] rozdzielić martyrologium od normatywnej odpowiedzi.

**Tests**

- [x] Backend: widoczność publiczna, aktywne kalendarze i wpisy stałe.
- [x] Frontend: pusta data nie oznacza „nikt”.
- [x] E2E: profil→dzień→profil bez zmiany kalendarza.

**Infrastructure**

- [x] Cache per calendar/date i wersja danych.
- [x] bez silnika reguł w tym przyroście.

**Definition of Done**

- [x] Publiczny profil pokazuje wszystkie aktywne stałe wspomnienia z pochodzeniem.
- [x] komunikat fixed-only widoczny.
- [x] daty strefy Europe/Warsaw spójne z today.

**Dependencies**

002, 009; resolver 021 niezależnie później.

**Stan implementacji (2026-10-21)**

Dodano publiczny odczyt `GET /api/v1/persons/{id_or_slug}/commemorations`.
Zwraca wyłącznie opublikowane osoby, aktywne kalendarze i stałe wpisy z
pochodzeniem. `CalendarCoverageSchema` jasno oznacza zakres `fixed_only`.
Profil pokazuje tabelę dat według kalendarza, zakres opracowania, źródło oraz
link do dnia w kalendarzu. Strony dnia i miesiąca również pokazują zakres
`fixed_only` i rozróżniają pustą datę od braku dnia w kalendarzu. Odpowiedź dnia
udostępnia osobne pola `normative_entries` i `martyrology_entries`, a UI pokazuje
martyrologium w wydzielonej sekcji bez wpływu na główne wspomnienie. Playwright
sprawdza przejście profil → dzień → profil z zachowaniem kodu kalendarza. Publiczne
odpowiedzi dnia i miesiąca są cache'owane w Redis z TTL, wersją danych oraz kluczem
obejmującym datę, kalendarz i warstwy; awaria Redis wykonuje bezpieczny fallback do DB.
Izolowany test frontendowy pustej daty potwierdza komunikat o braku opracowania i brak
sugerowania, że danego dnia „nikt” nie występuje.

**Risk**

Odbiorca może nadal traktować listę jako ordo; test z użytkownikiem liturgicznym.

**Priority**

P1; faza 1; Priority Score 47.81. Techniczna: **4/10 (średnia)**; dane: **5/10**; utrzymanie: **3/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-012 — Dostępność i mobilne wykonanie zadań

**Goal**

Mogę samodzielnie wyszukać i przeczytać profil bez bariery interfejsu.

**Why**

Filtry i hero opóźniają dostęp do treści; część pól ma tylko tekst obok, focus bywa niewidoczny.

**User Story**

**As a** czytelnik używający telefonu lub klawiatury  
**I want** wykonać wyszukiwanie i odczyt treści na telefonie oraz klawiaturą  
**So that** Mogę samodzielnie wyszukać i przeczytać profil bez bariery interfejsu.

**Backend**

- [x] Bez nowych endpointów.
- [x] zachować semantyczne błędy walidacji i nazwy pól.

**Database**

- [x] Bez zmian DB.

**Frontend**

- [x] Skip link i jeden main w web.
- [x] label wyszukiwania.
- [x] peer-focus-visible dla checkboxów.
- [x] mobile filter drawer.
- [x] label/id/aria-describedby w admin.
- [x] zarządzanie focus w dialogach i błędach.
- [x] prefers-reduced-motion.

**Tests**

- [x] Backend: bez nowych testów dla CSS.
- [x] Frontend: axe lub równoważny check, kontrast i semantyka etykiet.
- [x] E2E: keyboard-only i 390 px, 200% zoom, czytnik ekranu dla formularza i listy.

**Infrastructure**

- [x] Brak nowych usług.
- [x] automatyczny accessibility smoke w CI.

**Definition of Done**

- [x] Zero krytycznych naruszeń w objętych ekranach.
- [x] kompletna obsługa klawiaturą.
- [x] focus widoczny.
- [x] brak poziomego przewijania w testowanych breakpointach.
- [x] wynik nie znika pod drawerem.

**Dependencies**

009 i 007 dla docelowego układu, proste label/focus niezależne.

**Risk**

Automatyczny test nie dowodzi pełnego WCAG; potrzebna próba manualna.

**Priority**

P1; faza 1; Priority Score 49.03. Techniczna: **4/10 (średnia)**; dane: **1/10**; utrzymanie: **3/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-013 — Analityka sukcesu użytkownika

**Goal**

Podejmuję decyzje na podstawie wykonanych zadań, nie tylko wizyt.

**Why**

Brak danych o sukcesie wyszukiwania, zero-results i korzystaniu ze źródeł.

**User Story**

**As a** właściciel produktu  
**I want** mierzyć, czy czytelnik rozwiązał swoje zadanie  
**So that** Podejmuję decyzje na podstawie wykonanych zadań, nie tylko wizyt.

**Backend**

- [x] Event ingestion (własny POST /events lub wybrany produkt) z allowlist schema, anon session_id, event/query class.
- [x] nie zbierać domyślnie raw text i PII.
- [x] agregaty search success i zero-results.

**Database**

- [x] Jeśli własny collector: ProductEvent z datą/typem/małym payload i retencją, indeks time+event.
- [x] agregaty dzienne. Nie zapisywać pełnych danych użytkownika w domenowej Person DB.

**Frontend**

- [x] Instrumentacja search submitted/results/opened, filters, source click, relation, feedback.
- [x] session state ograniczony i opisany.
- [x] panel baseline dla PM.

**Tests**

- [x] Backend: walidacja eventów, redakcja i retencja.
- [x] Frontend: jeden event na działanie, bez duplikacji hydration.
- [x] E2E: ścieżka search→profile→source składa się w poprawny funnel.

**Infrastructure**

- [x] Lekki collector/analytics.
- [x] limit kosztu i dostęp do agregatów, nie szerokich surowych logów.

**Definition of Done**

- [ ] Baseline 4 tygodnie.
- [x] zdarzenia udokumentowane.
- [x] North Star pokazuje osobno behawioralne proxy i deklarację czytelnika „pomogło”; samoocena nie jest prezentowana jako obiektywny dowód sukcesu.
- [x] dane prywatne nie są wymagane do statystyk — agregaty używają wyłącznie klas zdarzeń i zahaszowanych sesji, bez zapytań, PII ani wolnego tekstu.

**Dependencies**

001; krótka decyzja polityki danych.

**Risk**

Proxy może nagradzać długi czas zagubienia; walidacja w badaniach.

**Priority**

P1; faza 0; Priority Score 47.59. Techniczna: **4/10 (średnia)**; dane: **2/10**; utrzymanie: **4/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-025 — Kolejki jakości i odpowiedzialność za dane

**Goal**

Widzę konkretne problemy, zakres pokrycia i kolejność pracy.

**Why**

Kompletność i stałe confidence mogą być odczytywane jako prawdziwość, a braki nie mają właściciela.

**User Story**

**As a** redaktor prowadzący  
**I want** przypisać właściciela konkretnemu problemowi jakości i śledzić naprawę  
**So that** Widzę konkretne problemy, zakres pokrycia i kolejność pracy.

**Backend**

- [x] Rozwinąć EditorialQualityPolicy: osobno liczyć kompletność treści, przypisanych źródeł i mediów; wartości są pokryciem checklisty, nie oceną prawdziwości.
- [x] QualityIssueSchema z rule_version, field, evidence i severity; UI pozwala rozwinąć pole i uzasadnienie issue.
- [ ] GET /quality/issues paginated, PATCH assignment/status.
- [ ] nie mieszać rule score z AI probability.

**Database**

- [ ] QualityIssue przy potrzebie trwałego assignment, resolution i waivers.
- [ ] indeks status/owner/severity.
- [ ] reguły obliczalne nie wymagają utrwalania każdej oceny przy każdym odczycie.

**Frontend**

- [ ] Quality dashboard: kategoria, właściciel, wyjaśnienie reguły, zakres danych.
- [x] usunąć fałszywy confidence — stałe 85/95% heurystyki duplikatów nie są przedstawiane jako prawdopodobieństwo; panel pokazuje uzasadnienie dopasowania.
- [ ] stan filtrów URL, revalidate po poprawce.

**Tests**

- [ ] Backend: te same blockery co publish policy, source deleted, conflict dat.
- [ ] Frontend: etykiety kompletność/recenzja.
- [ ] E2E: problem→poprawka→zniknięcie issue i zachowanie audit trail.

**Infrastructure**

- [ ] Ciężkie walidacje okresowe przez job.
- [ ] v1 zapytania SQL.

**Definition of Done**

- [ ] 34 legacy braki mają listę i właściciela.
- [ ] każda ocena ma wersję reguły i wyjaśnienie.
- [ ] ręczne zamknięcie nie ukrywa niepoprawionego źródła bez powodu.

**Dependencies**

001, 003, 013; 016 dla reguł twierdzeń.

**Risk**

Goodhart: dopisywanie treści tylko dla wyniku; mierzyć próbki jakości merytorycznej.

**Priority**

P1; faza 2; Priority Score 42.09. Techniczna: **5/10 (średnia)**; dane: **5/10**; utrzymanie: **4/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-037 — Gotowość operacyjna, backup i monitoring

**Goal**

Mogę wykryć awarię, ograniczyć jej skutki i odtworzyć usługę z danymi.

**Why**

Są fundamenty CI/health/backup, ale prod Compose nie uruchamia workerów i pełnego monitoringu.

**User Story**

**As a** operator aplikacji  
**I want** wykryć awarię i odtworzyć działanie aplikacji wraz z danymi  
**So that** Mogę wykryć awarię, ograniczyć jej skutki i odtworzyć usługę z danymi.

**Backend**

- [ ] Health readiness per required capability, metrics job age/search lag/publication failure, structured logs z redakcją PII.
- [ ] implementować cleanup tokens zamiast stub lub wyłączyć harmonogram.
- [ ] release ID w błędach.

**Database**

- [ ] Backup DB+storage manifest.
- [ ] retencja AuditLog/RefreshToken.
- [ ] indeksy cleanup według pomiaru.
- [ ] restore do izolowanego środowiska, brak zmian aplikacyjnych tylko dla dashboardu.

**Frontend**

- [ ] Błędy API z request_id i jasnym stanem ponów.
- [ ] error tracking web/admin.
- [ ] status funkcji dla operatora, nie fałszywe flagi.

**Tests**

- [ ] Backend: health dependency failure, cleanup bounds.
- [ ] Frontend: awaria i recovery.
- [ ] E2E/ops: restore danych i plików, worker crash/retry, smoke prod routes i migracja.

**Infrastructure**

- [ ] Prod worker/beat gdy włączone joby, monitoring backend+FE, alert routing, TLS, prywatne sieci, memory/CPU budgets.
- [ ] rozdzielić durable queue od evicting cache.

**Definition of Done**

- [ ] Udokumentowany test RPO/RTO, działający alert z właścicielem, test przywrócenia pliku+rekordu.
- [ ] niewdrożone capability wyłączone.
- [ ] brak fałszywych success tasków.

**Dependencies**

Przegląd istniejących Compose i scripts; kolejne moduły według faz.

**Risk**

Zbyt dużo infrastruktury przed obciążeniem; utrzymać minimalny produkcyjny zestaw.

**Priority**

P1; faza 0; Priority Score 37.69. Techniczna: **6/10 (średnia)**; dane: **3/10**; utrzymanie: **6/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-038 — Ochrona dostępu, zasobów i sesji

**Goal**

Konto i usługa mają realne zabezpieczenia odpowiadające sposobowi wdrożenia.

**Why**

Limiter obejmuje logowanie, nie wszystkie kosztowne endpointy; MFA/CSRF config nie dowodzą ochrony; CSP nie obejmuje portalu.

**User Story**

**As a** administrator i czytelnik  
**I want** chronić konto i ograniczać nadużycia zasobów aplikacji  
**So that** Konto i usługa mają realne zabezpieczenia odpowiadające sposobowi wdrożenia.

**Backend**

- [ ] Public/API/AI/import/upload rate policies na Redis/edge.
- [ ] Origin check cookie auth, JWT/refresh regression.
- [ ] MFA enroll/verify/recovery z osobnymi commands i audit.
- [ ] permission checks na wszystkich nowych writes. Ustalić granicę logout access token lifetime.

**Database**

- [ ] MFA recovery hashes i szyfrowany secret jeśli feature aktywna.
- [ ] session family/revocation zależnie od polityki.
- [ ] indeksy cleanup.
- [ ] żadne plaintext recovery codes w DB.

**Frontend**

- [ ] Admin MFA setup/recovery i sessions UI dopiero po backend policy.
- [ ] CSP w Next/Nginx report-only→enforce.
- [ ] komunikaty 429 z Retry-After.
- [ ] bez tokenów w localStorage.

**Tests**

- [ ] Backend: rate limit race, Redis failure policy, CSRF Origin, MFA recovery reuse, permissions.
- [ ] Frontend: 429 i expired session.
- [ ] E2E izolowane: login/refresh/logout, nagłówki dokumentu web/admin, brak bypass publish.

**Infrastructure**

- [ ] Trusted proxy config, TLS i CSP.
- [ ] limit provider kosztów.
- [ ] bez publikowania danych/logów testowych.

**Definition of Done**

- [ ] Limity są egzekwowane w runtime.
- [ ] security settings mają testy działania.
- [ ] MFA działa end-to-end albo nie jest reklamowane.
- [ ] backup/recovery nie otwiera obejścia auth.

**Dependencies**

005, 037; istniejący RBAC i auth zachować.

**Risk**

Lockout administratora i CSP łamiący UI; etap report-only i test recovery.

**Priority**

P1; faza 0; Priority Score 39.58. Techniczna: **6/10 (średnia)**; dane: **2/10**; utrzymanie: **6/10**. Są to koszty względne, nie obietnica liczby dni.

## FEATURE-016 — Twierdzenia, cytowania i rozbieżności

**Goal**

Wiem, które źródło wspiera datę, patronat lub opis i gdzie źródła się różnią.

**Why**

PersonSource dokumentuje rekord, ale nie konkretne zdanie ani relację.

**User Story**

**As a** badacz weryfikujący konkretny fakt  
**I want** sprawdzić źródło konkretnej informacji i porównać rozbieżne wersje  
**So that** Wiem, które źródło wspiera datę, patronat lub opis i gdzie źródła się różnią.

**Backend**

- [ ] AssertionService i EvidenceService.
- [ ] GET /persons/{id}/assertions, /assertions/{id}/evidence.
- [ ] chronione commands create/review z revision i predicate whitelist.
- [ ] public DTO bez editor_notes.
- [ ] supports/contradicts/mentions.

**Database**

- [ ] Assertion(person_id,predicate,typed_value,qualifiers,status,revision_id), Evidence(source_id,assertion_id,locator,quote,relation,reviewed_at), ContentCitation(block_id,revision_id,evidence_id).
- [ ] Source identity/fasada dla Bibliography/HistoricalSource.
- [ ] CHECK typu wartości, FK i indeks assertion/person.

**Frontend**

- [ ] Inline citation anchors i drawer ze źródłem.
- [ ] porównanie wariantów dat.
- [ ] edytor przypisu przy polu/bloku, source picker.
- [ ] query keyed by revision.
- [ ] SSR public.

**Tests**

- [ ] Backend: public/private i FK, alternatywne wartości, publikacja tylko review.
- [ ] Frontend: stabilność anchor po edycji.
- [ ] E2E: fakt→dwa sprzeczne źródła→cytowanie konkretnej wersji.

**Infrastructure**

- [ ] Bez graph DB.
- [ ] opcjonalny link checker jako job po 037.

**Definition of Done**

- [ ] Pilotaż 20 profili: daty, patronaty i uznanie mają evidence.
- [ ] brak przypisu do nieistniejącego bloku.
- [ ] status pewności ma kryteria, a nie stały procent.
- [ ] export zachowuje provenance.

**Dependencies**

002, 004, 003.

**Risk**

Koszt redakcyjny i licencje cytatów; zacząć od kilku predykatów.

**Priority**

P2; faza 3; Priority Score 35.55. Techniczna: **8/10 (wysoka)**; dane: **9/10**; utrzymanie: **7/10**. Są to koszty względne, nie obietnica liczby dni.

