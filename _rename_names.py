# one-off: rename files and symbols so the purpose is visible
from pathlib import Path
import shutil
import re

root = Path(r"C:\Users\Falco\Downloads\瞬防")

def move(src: Path, dst: Path) -> None:
    if not src.exists():
        print("MISSING", src)
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        print("ALREADY", dst)
        return
    shutil.move(str(src), str(dst))
    print("moved", dst.relative_to(root))

url_src = root / "research" / "url_guard"
url_dst = root / "research" / "url_checker"
if url_src.exists():
    url_src.rename(url_dst)
    print("moved folder url_checker")
cache = url_dst / "__pycache__"
if cache.exists():
    shutil.rmtree(cache)

move(url_dst / "guard.py", url_dst / "check_url.py")
move(url_dst / "demo.py", url_dst / "run_url_checker_demo.py")
move(url_dst / "export_model.py", url_dst / "export_url_model_to_browser.py")
move(url_dst / "model.joblib", url_dst / "url_checker_model.joblib")

app = root / "shunfang" / "src"
move(app / "lib" / "url-guard.ts", app / "lib" / "check-url.ts")
move(app / "lib" / "detect.ts", app / "lib" / "check-message.ts")
move(app / "lib" / "secrets.ts", app / "lib" / "find-secret-in-reply.ts")
move(app / "lib" / "samples.ts", app / "lib" / "sample-messages.ts")
move(app / "components" / "guard-app.tsx", app / "components" / "shunfang-app.tsx")
move(app / "components" / "url-panel.tsx", app / "components" / "url-checker-panel.tsx")
move(app / "components" / "read-panel.tsx", app / "components" / "read-message-panel.tsx")
move(app / "components" / "guard-panel.tsx", app / "components" / "stop-before-scan-panel.tsx")
move(app / "components" / "shield-panel.tsx", app / "components" / "block-secret-reply-panel.tsx")
move(app / "components" / "study-panel.tsx", app / "components" / "experiment-notes-panel.tsx")
move(app / "components" / "highlighted.tsx", app / "components" / "highlight-matched-words.tsx")

research = root / "research"
move(research / "train_detector.py", research / "train_message_checker.py")
move(research / "train_embed_ppt.py", research / "compare_sentence_vector_models.py")
move(research / "compare_classifiers.py", research / "compare_message_classifiers.py")
move(research / "compare_trees.py", research / "compare_tree_and_neighbor_models.py")
move(research / "eval_llm.py", research / "compare_qwen_zero_shot.py")
move(research / "train_distilbert.py", research / "fine_tune_distilbert.py")
move(research / "check-infer.ts", research / "check_message_checker_matches_python.ts")

def sub(path: Path, pairs: list[tuple[str, str]]) -> None:
    text = path.read_text(encoding="utf-8")
    for old, new in pairs:
        if old not in text:
            print("MISS", path.name, old[:70])
        else:
            text = text.replace(old, new)
    path.write_text(text, encoding="utf-8")
    print("edited", path.relative_to(root))

sub(url_dst / "check_url.py", [
    ("MODEL = ROOT / \"model.joblib\"", "MODEL = ROOT / \"url_checker_model.joblib\""),
    ("hostname_of", "hostname_from_url"),
    ("display_host", "hostname_in_unicode"),
    ("registered_domain", "registrable_domain"),
    ("is_short", "is_shortened_link"),
    ("hosting_suffix", "user_hosted_site_suffix"),
    ("fold_token", "fold_lookalike_characters"),
    ("edit_distance", "character_edit_distance"),
    ("is_official", "is_real_brand_site"),
    ("brand_hit", "brand_being_impersonated"),
    ("numeric_row", "hostname_number_features"),
    ("class Guard:", "class UrlChecker:"),
    ("-> Guard:", "-> UrlChecker:"),
    ("return Guard(", "return UrlChecker("),
    ("def domain_score", "def scam_score_for_hostname"),
    ("self.domain_score", "self.scam_score_for_hostname"),
    ("def judge(", "def judge_url("),
    (".judge(", ".judge_url("),
    ("def site_key", "def split_group_for_url"),
    ("site_key", "split_group_for_url"),
    ("def load_frame", "def load_labeled_url_table"),
    ("load_frame(", "load_labeled_url_table("),
    ("def fit(", "def train_hostname_model("),
    ("= fit(", "= train_hostname_model("),
    ("def is_phish_call", "def counts_as_a_block"),
    ("is_phish_call", "counts_as_a_block"),
    ("def evaluate(", "def measure_held_out_accuracy("),
    ("evaluate(", "measure_held_out_accuracy("),
    ("def error_samples", "def sample_wrong_calls"),
    ("error_samples(", "sample_wrong_calls("),
    ("def showcase", "def judge_showcase_urls"),
    ("showcase()", "judge_showcase_urls()"),
])

text = (url_dst / "check_url.py").read_text(encoding="utf-8")
text = re.sub(r"\bguard\b", "checker", text)
if "Guard = UrlChecker" not in text:
    text = text.rstrip() + "\n\nGuard = UrlChecker\n"
(url_dst / "check_url.py").write_text(text, encoding="utf-8")
print("aliased Guard")

sub(url_dst / "run_url_checker_demo.py", [
    ("from guard import MODEL, Guard", "from check_url import MODEL, Guard"),
    ("GUARD = joblib.load(MODEL)", "CHECKER = joblib.load(MODEL)"),
    ("GUARD.judge(", "CHECKER.judge_url("),
    ("class Handler(", "class UrlCheckerRequestHandler("),
    ("Handler)", "UrlCheckerRequestHandler)"),
])

sub(url_dst / "export_url_model_to_browser.py", [
    ("import guard", "import check_url"),
    ("guard.Guard", "check_url.Guard"),
    ("guard.numeric_row", "check_url.hostname_number_features"),
    ("def char_wb", "def character_pieces"),
    ("char_wb(", "character_pieces("),
    ("def hashed_counts", "def hashed_character_counts"),
    ("hashed_counts(", "hashed_character_counts("),
    ("def domain_score", "def scam_score_from_weights"),
    ("domain_score(", "scam_score_from_weights("),
    ("model.domain_score", "model.scam_score_for_hostname"),
    ("model.judge(", "model.judge_url("),
    ("model.joblib", "url_checker_model.joblib"),
])

sub(app / "lib" / "check-url.ts", [
    ("function endsWithLabel", "function hostEndsWithDomain"),
    ("endsWithLabel(", "hostEndsWithDomain("),
    ("export function hostnameOf", "export function hostnameFromUrl"),
    ("hostnameOf(", "hostnameFromUrl("),
    ("function punyDigit", "function punycodeDigitValue"),
    ("punyDigit(", "punycodeDigitValue("),
    ("function adaptBias", "function punycodeBias"),
    ("adaptBias(", "punycodeBias("),
    ("function decodePuny", "function decodePunycode"),
    ("decodePuny(", "decodePunycode("),
    ("function displayHost", "function hostnameInUnicode"),
    ("displayHost(", "hostnameInUnicode("),
    ("function registeredDomain", "function registrableDomain"),
    ("registeredDomain(", "registrableDomain("),
    ("function isShort", "function isShortenedLink"),
    ("isShort(", "isShortenedLink("),
    ("function hostingSuffix", "function userHostedSiteSuffix"),
    ("hostingSuffix(", "userHostedSiteSuffix("),
    ("function foldToken", "function foldLookalikeCharacters"),
    ("foldToken(", "foldLookalikeCharacters("),
    ("function editDistance", "function characterEditDistance"),
    ("editDistance(", "characterEditDistance("),
    ("function isOfficial", "function isRealBrandSite"),
    ("isOfficial(", "isRealBrandSite("),
    ("function brandHit", "function brandBeingImpersonated"),
    ("brandHit(", "brandBeingImpersonated("),
    ("function numericRow", "function hostnameNumberFeatures"),
    ("numericRow(", "hostnameNumberFeatures("),
    ("function charWb", "function characterPieces"),
    ("charWb(", "characterPieces("),
    ("function decodeCoef", "function decodeModelWeights"),
    ("decodeCoef(", "decodeModelWeights("),
    ("function coefOf", "function modelWeights"),
    ("coefOf(", "modelWeights("),
    ("function domainScore", "function scamScoreForHostname"),
    ("domainScore(", "scamScoreForHostname("),
])

sub(app / "lib" / "check-message.ts", [
    ("export type DetectorModel", "export type MessageCheckerModel"),
    ("model: DetectorModel", "model: MessageCheckerModel"),
    ("function askFor", "function whatTheMessageAsksFor"),
    ("askFor(", "whatTheMessageAsksFor("),
    ("function explain", "function explainTheReading"),
    ("explain(", "explainTheReading("),
    ("export function analyze", "export function checkMessage"),
])

sub(app / "lib" / "find-secret-in-reply.ts", [
    ("export function findSecret", "export function findSecretInReply"),
])

sub(app / "lib" / "sample-messages.ts", [
    ("export const samples", "export const sampleMessages"),
])

sub(app / "components" / "highlight-matched-words.tsx", [
    ("@/lib/detect", "@/lib/check-message"),
    ("export function Highlighted", "export function HighlightMatchedWords"),
])

sub(app / "components" / "url-checker-panel.tsx", [
    ("@/lib/url-guard", "@/lib/check-url"),
    ("export function UrlPanel", "export function UrlCheckerPanel"),
])

sub(app / "components" / "read-message-panel.tsx", [
    ("@/components/highlighted", "@/components/highlight-matched-words"),
    ("Highlighted", "HighlightMatchedWords"),
    ("@/lib/detect", "@/lib/check-message"),
    ("DetectorModel", "MessageCheckerModel"),
    ("analyze(", "checkMessage("),
    ("@/lib/samples", "@/lib/sample-messages"),
    ("{ samples }", "{ sampleMessages }"),
    ("samples.", "sampleMessages."),
    ("samples[", "sampleMessages["),
    ("function ResultCard", "function MessageResultCard"),
    ("<ResultCard", "<MessageResultCard"),
    ("function EmotionList", "function EmotionHitList"),
    ("<EmotionList", "<EmotionHitList"),
    ("export function ReadPanel", "export function ReadMessagePanel"),
])

sub(app / "components" / "stop-before-scan-panel.tsx", [
    ("@/lib/detect", "@/lib/check-message"),
    ("DetectorModel", "MessageCheckerModel"),
    ("analyze(", "checkMessage("),
    ("@/lib/samples", "@/lib/sample-messages"),
    ("{ samples }", "{ sampleMessages }"),
    ("samples.", "sampleMessages."),
    ("samples[", "sampleMessages["),
    ("export function GuardPanel", "export function StopBeforeScanPanel"),
])

sub(app / "components" / "block-secret-reply-panel.tsx", [
    ("@/lib/detect", "@/lib/check-message"),
    ("DetectorModel", "MessageCheckerModel"),
    ("analyze(", "checkMessage("),
    ("@/lib/samples", "@/lib/sample-messages"),
    ("{ samples }", "{ sampleMessages }"),
    ("samples.", "sampleMessages."),
    ("samples.find", "sampleMessages.find"),
    ("@/lib/secrets", "@/lib/find-secret-in-reply"),
    ("findSecret", "findSecretInReply"),
    ("export function ShieldPanel", "export function BlockSecretReplyPanel"),
    ("function BubbleView", "function ChatBubble"),
    ("<BubbleView", "<ChatBubble"),
])

sub(app / "components" / "experiment-notes-panel.tsx", [
    ("function pct(", "function formatPercent("),
    ("pct(", "formatPercent("),
    ("function caught(", "function countCaughtScams("),
    ("caught(", "countCaughtScams("),
    ("export function StudyPanel", "export function ExperimentNotesPanel"),
])

sub(app / "components" / "shunfang-app.tsx", [
    ("@/components/guard-panel", "@/components/stop-before-scan-panel"),
    ("GuardPanel", "StopBeforeScanPanel"),
    ("@/components/read-panel", "@/components/read-message-panel"),
    ("ReadPanel", "ReadMessagePanel"),
    ("@/components/shield-panel", "@/components/block-secret-reply-panel"),
    ("ShieldPanel", "BlockSecretReplyPanel"),
    ("@/components/study-panel", "@/components/experiment-notes-panel"),
    ("StudyPanel", "ExperimentNotesPanel"),
    ("@/components/url-panel", "@/components/url-checker-panel"),
    ("UrlPanel", "UrlCheckerPanel"),
    ("@/lib/detect", "@/lib/check-message"),
    ("DetectorModel", "MessageCheckerModel"),
    ("export function GuardApp", "export function ShunfangApp"),
])

sub(app / "app" / "page.tsx", [
    ("@/components/guard-app", "@/components/shunfang-app"),
    ("GuardApp", "ShunfangApp"),
])

sub(research / "check_message_checker_matches_python.ts", [
    ("../shunfang/src/lib/detect.ts", "../shunfang/src/lib/check-message.ts"),
    ("analyze", "checkMessage"),
    ("DetectorModel", "MessageCheckerModel"),
    ("../shunfang/src/lib/samples.ts", "../shunfang/src/lib/sample-messages.ts"),
    ("{ samples }", "{ sampleMessages }"),
    ("of samples", "of sampleMessages"),
])

for path in research.glob("*.py"):
    text = path.read_text(encoding="utf-8")
    original = text
    text = text.replace("import train_detector as td", "import train_message_checker as message_data")
    text = text.replace("import train_embed_ppt as te", "import compare_sentence_vector_models as sentence_models")
    text = text.replace("import compare_classifiers as cc", "import compare_message_classifiers as message_classifiers")
    text = text.replace("td.", "message_data.")
    text = text.replace("te.", "sentence_models.")
    text = text.replace("cc.", "message_classifiers.")
    if text != original:
        path.write_text(text, encoding="utf-8")
        print("imports", path.name)

for path in [root / "README.md", root / "README-userguide.md"]:
    if not path.exists():
        print("no", path.name)
        continue
    text = path.read_text(encoding="utf-8")
    text = text.replace("research/url_guard/", "research/url_checker/")
    text = text.replace("research/train_detector.py", "research/train_message_checker.py")
    text = text.replace("research/check-infer.ts", "research/check_message_checker_matches_python.ts")
    text = text.replace("`check-infer.ts`", "`check_message_checker_matches_python.ts`")
    text = text.replace("research/compare_classifiers.py", "research/compare_message_classifiers.py")
    text = text.replace("research/compare_trees.py", "research/compare_tree_and_neighbor_models.py")
    text = text.replace("research/train_embed_ppt.py", "research/compare_sentence_vector_models.py")
    text = text.replace("research/eval_llm.py", "research/compare_qwen_zero_shot.py")
    path.write_text(text, encoding="utf-8")
    print("docs", path.name)

leftover = root / "_en_study.py"
if leftover.exists():
    leftover.unlink()
    print("removed _en_study.py")
