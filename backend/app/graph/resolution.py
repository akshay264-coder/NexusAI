import re
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Tuple
from backend.app.schemas.graph import (
    EntityResolutionCandidate,
    EntityResolutionResult,
    NodeType,
)

LEGAL_SUFFIXES = {
    "inc",
    "inc.",
    "incorporated",
    "corp",
    "corp.",
    "corporation",
    "co",
    "co.",
    "company",
    "ltd",
    "ltd.",
    "limited",
    "llc",
    "gmbh",
    "ag",
    "plc",
    "pte",
    "sa",
    "kk",
}


def normalize_text(value: str) -> str:
    """Normalize whitespace and casing deterministically."""
    return re.sub(r"\s+", " ", (value or "").strip().lower())


def normalize_legal_name(name: str) -> str:
    """Normalize corporate name by removing punctuation and trailing legal suffixes."""
    cleaned = normalize_text(name)
    cleaned = re.sub(r"[^\w\s-]", " ", cleaned)
    tokens = [t for t in cleaned.split() if t]
    while tokens and tokens[-1] in LEGAL_SUFFIXES:
        tokens.pop()
    return " ".join(tokens)


class EntityRecord:
    """Internal registry record for a canonical entity."""

    def __init__(
        self,
        canonical_id: str,
        name: str,
        node_type: NodeType,
        aliases: Optional[List[str]] = None,
        external_ids: Optional[Dict[str, str]] = None,
    ):
        self.canonical_id = canonical_id.strip()
        self.name = name.strip()
        self.node_type = node_type
        self.aliases = list(dict.fromkeys([a.strip() for a in (aliases or []) if a and a.strip()]))
        self.external_ids = dict(external_ids or {})


class EntityResolutionService:
    """Deterministic-first entity normalization, resolution, and collision detection service."""

    def __init__(self, default_fuzzy_threshold: float = 0.82):
        self.default_fuzzy_threshold = default_fuzzy_threshold
        self._entities: Dict[str, EntityRecord] = {}
        self._external_index: Dict[str, List[str]] = {}
        self.audit_log: List[EntityResolutionResult] = []

    def register_entity(
        self,
        canonical_id: str,
        name: str,
        node_type: NodeType,
        aliases: Optional[List[str]] = None,
        external_ids: Optional[Dict[str, str]] = None,
    ) -> EntityRecord:
        """Register or update a canonical entity and index its external IDs and aliases."""
        cid = canonical_id.strip()
        if cid in self._entities:
            existing = self._entities[cid]
            for alias in aliases or []:
                if alias and alias.strip() and alias.strip() not in existing.aliases:
                    existing.aliases.append(alias.strip())
            if external_ids:
                existing.external_ids.update(external_ids)
            record = existing
        else:
            record = EntityRecord(
                canonical_id=cid,
                name=name,
                node_type=node_type,
                aliases=aliases,
                external_ids=external_ids,
            )
            self._entities[cid] = record

        for ext_key, ext_val in record.external_ids.items():
            if ext_val:
                idx_key = f"{ext_key.lower()}:{normalize_text(str(ext_val))}"
                bucket = self._external_index.setdefault(idx_key, [])
                if cid not in bucket:
                    bucket.append(cid)
                raw_key = normalize_text(str(ext_val))
                raw_bucket = self._external_index.setdefault(raw_key, [])
                if cid not in raw_bucket:
                    raw_bucket.append(cid)

        return record

    def detect_potential_duplicates(self, similarity_threshold: float = 0.85) -> List[Dict[str, object]]:
        """Detect potential duplicate entities sharing normalized names or high similarity."""
        records = list(self._entities.values())
        duplicates: List[Dict[str, object]] = []
        for i in range(len(records)):
            for j in range(i + 1, len(records)):
                r1, r2 = records[i], records[j]
                if r1.node_type != r2.node_type:
                    continue
                n1 = normalize_legal_name(r1.name)
                n2 = normalize_legal_name(r2.name)
                if not n1 or not n2:
                    continue
                score = 1.0 if n1 == n2 else SequenceMatcher(None, n1, n2).ratio()
                if score >= similarity_threshold:
                    duplicates.append({
                        "entity_a": r1.canonical_id,
                        "name_a": r1.name,
                        "entity_b": r2.canonical_id,
                        "name_b": r2.name,
                        "similarity": round(score, 4),
                        "reason": "Exact normalized legal name match" if n1 == n2 else "High lexical similarity",
                    })
        return duplicates

    def resolve(
        self,
        query: str,
        expected_type: Optional[NodeType] = None,
        external_id: Optional[str] = None,
        fuzzy_threshold: Optional[float] = None,
    ) -> EntityResolutionResult:
        """Resolve an entity query deterministically before conservative fuzzy matching."""
        threshold = fuzzy_threshold if fuzzy_threshold is not None else self.default_fuzzy_threshold
        raw_query = (query or "").strip()
        norm_query = normalize_text(raw_query)
        norm_legal_query = normalize_legal_name(raw_query)

        pool = [
            rec for rec in self._entities.values()
            if expected_type is None or rec.node_type == expected_type
        ]

        # 0. External ID check (SEC CIK, Open Supply Hub ID, etc.)
        if external_id:
            ext_norm = normalize_text(external_id)
            matched_cids = [
                cid for cid in self._external_index.get(ext_norm, [])
                if cid in self._entities and (expected_type is None or self._entities[cid].node_type == expected_type)
            ]
            if len(matched_cids) == 1:
                rec = self._entities[matched_cids[0]]
                return self._record_audit(EntityResolutionResult(
                    query=raw_query,
                    resolved=True,
                    resolution_status="RESOLVED",
                    canonical_id=rec.canonical_id,
                    canonical_name=rec.name,
                    node_type=rec.node_type,
                    match_score=1.0,
                    match_method="EXACT_EXTERNAL_ID",
                    reason=f"Matched external identifier '{external_id}'.",
                    candidates=[self._to_candidate(rec, 1.0, "EXACT_EXTERNAL_ID")],
                ))
            if len(matched_cids) > 1:
                candidates = [self._to_candidate(self._entities[c], 1.0, "EXTERNAL_ID_COLLISION") for c in matched_cids]
                return self._record_audit(EntityResolutionResult(
                    query=raw_query,
                    resolved=False,
                    resolution_status="UNCERTAIN_MANUAL_REVIEW",
                    match_score=1.0,
                    match_method="EXTERNAL_ID_COLLISION",
                    reason=f"External identifier '{external_id}' collides across {len(matched_cids)} entities.",
                    candidates=candidates,
                ))

        # 1. Exact canonical ID
        for rec in pool:
            if normalize_text(rec.canonical_id) == norm_query:
                return self._record_audit(EntityResolutionResult(
                    query=raw_query,
                    resolved=True,
                    resolution_status="RESOLVED",
                    canonical_id=rec.canonical_id,
                    canonical_name=rec.name,
                    node_type=rec.node_type,
                    match_score=1.0,
                    match_method="EXACT_CANONICAL_ID",
                    reason=f"Matched canonical ID '{rec.canonical_id}'.",
                    candidates=[self._to_candidate(rec, 1.0, "EXACT_CANONICAL_ID")],
                ))

        # Also check if query itself is an indexed external identifier (e.g. TW202112345678)
        if norm_query in self._external_index:
            matched_cids = [
                cid for cid in self._external_index[norm_query]
                if cid in self._entities and (expected_type is None or self._entities[cid].node_type == expected_type)
            ]
            if len(matched_cids) == 1:
                rec = self._entities[matched_cids[0]]
                return self._record_audit(EntityResolutionResult(
                    query=raw_query,
                    resolved=True,
                    resolution_status="RESOLVED",
                    canonical_id=rec.canonical_id,
                    canonical_name=rec.name,
                    node_type=rec.node_type,
                    match_score=1.0,
                    match_method="EXACT_EXTERNAL_ID",
                    reason=f"Matched indexed external identifier '{raw_query}'.",
                    candidates=[self._to_candidate(rec, 1.0, "EXACT_EXTERNAL_ID")],
                ))

        # 2. Exact normalized name (including legal suffix normalization)
        exact_name_matches: List[EntityRecord] = []
        for rec in pool:
            if normalize_text(rec.name) == norm_query or (
                norm_legal_query and normalize_legal_name(rec.name) == norm_legal_query
            ):
                exact_name_matches.append(rec)

        if len(exact_name_matches) == 1:
            rec = exact_name_matches[0]
            return self._record_audit(EntityResolutionResult(
                query=raw_query,
                resolved=True,
                resolution_status="RESOLVED",
                canonical_id=rec.canonical_id,
                canonical_name=rec.name,
                node_type=rec.node_type,
                match_score=1.0,
                match_method="EXACT_NORMALIZED_NAME",
                reason=f"Matched normalized name '{rec.name}'.",
                candidates=[self._to_candidate(rec, 1.0, "EXACT_NORMALIZED_NAME")],
            ))
        if len(exact_name_matches) > 1:
            return self._record_audit(EntityResolutionResult(
                query=raw_query,
                resolved=False,
                resolution_status="UNCERTAIN_MANUAL_REVIEW",
                match_score=1.0,
                match_method="NORMALIZED_NAME_COLLISION",
                reason=f"Normalized name '{raw_query}' matches multiple canonical entities; manual review required.",
                candidates=[self._to_candidate(r, 1.0, "NORMALIZED_NAME_COLLISION") for r in exact_name_matches],
            ))

        # 3. Known alias
        alias_matches: List[EntityRecord] = []
        for rec in pool:
            for alias in rec.aliases:
                if normalize_text(alias) == norm_query or (
                    norm_legal_query and normalize_legal_name(alias) == norm_legal_query
                ):
                    alias_matches.append(rec)
                    break

        if len(alias_matches) == 1:
            rec = alias_matches[0]
            return self._record_audit(EntityResolutionResult(
                query=raw_query,
                resolved=True,
                resolution_status="RESOLVED",
                canonical_id=rec.canonical_id,
                canonical_name=rec.name,
                node_type=rec.node_type,
                match_score=0.98,
                match_method="KNOWN_ALIAS",
                reason=f"Matched registered alias for '{rec.name}'.",
                candidates=[self._to_candidate(rec, 0.98, "KNOWN_ALIAS")],
            ))
        if len(alias_matches) > 1:
            return self._record_audit(EntityResolutionResult(
                query=raw_query,
                resolved=False,
                resolution_status="UNCERTAIN_MANUAL_REVIEW",
                match_score=0.98,
                match_method="ALIAS_COLLISION",
                reason=f"Alias '{raw_query}' collides across {len(alias_matches)} entities.",
                candidates=[self._to_candidate(r, 0.98, "ALIAS_COLLISION") for r in alias_matches],
            ))

        # 4. Conservative fuzzy matching (never auto-merge ambiguous or low-confidence matches)
        scored: List[Tuple[EntityRecord, float]] = []
        target_cmp = norm_legal_query or norm_query
        for rec in pool:
            best = SequenceMatcher(None, target_cmp, normalize_legal_name(rec.name) or normalize_text(rec.name)).ratio()
            for alias in rec.aliases:
                alias_cmp = normalize_legal_name(alias) or normalize_text(alias)
                best = max(best, SequenceMatcher(None, target_cmp, alias_cmp).ratio())
            if best >= 0.65:
                scored.append((rec, round(best, 4)))

        scored.sort(key=lambda x: x[1], reverse=True)
        top_candidates = [self._to_candidate(r, s, "FUZZY_SIMILARITY") for r, s in scored[:3]]

        if scored:
            best_rec, best_score = scored[0]
            second_score = scored[1][1] if len(scored) > 1 else 0.0
            # Only auto-resolve if strictly above threshold AND clearly separated from runner-up
            if best_score >= threshold and (best_score - second_score) >= 0.08:
                return self._record_audit(EntityResolutionResult(
                    query=raw_query,
                    resolved=True,
                    resolution_status="RESOLVED",
                    canonical_id=best_rec.canonical_id,
                    canonical_name=best_rec.name,
                    node_type=best_rec.node_type,
                    match_score=best_score,
                    match_method="FUZZY_MATCH",
                    reason=f"Conservative fuzzy match ({best_score:.2f} >= {threshold:.2f}) with clear separation.",
                    candidates=top_candidates,
                ))
            return self._record_audit(EntityResolutionResult(
                query=raw_query,
                resolved=False,
                resolution_status="UNCERTAIN_MANUAL_REVIEW",
                match_score=best_score,
                match_method="FUZZY_UNCERTAIN",
                reason=f"Fuzzy similarity ({best_score:.2f}) is below auto-merge confidence or ambiguous; manual review required.",
                candidates=top_candidates,
            ))

        # 5. Unresolved
        return self._record_audit(EntityResolutionResult(
            query=raw_query,
            resolved=False,
            resolution_status="UNRESOLVED",
            match_score=0.0,
            match_method="NONE",
            reason=f"No canonical entity matched '{raw_query}'.",
            candidates=[],
        ))

    def _to_candidate(self, rec: EntityRecord, score: float, method: str) -> EntityResolutionCandidate:
        return EntityResolutionCandidate(
            canonical_id=rec.canonical_id,
            name=rec.name,
            node_type=rec.node_type,
            score=score,
            match_method=method,
        )

    def _record_audit(self, result: EntityResolutionResult) -> EntityResolutionResult:
        self.audit_log.append(result)
        return result
