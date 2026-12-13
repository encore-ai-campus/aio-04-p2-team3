"""일상어 질문 평가에서 사용하는 근로기준법 조문 후보."""
from __future__ import annotations

import re
import unicodedata

from .labor_terms import compact


# 마침표와 대조·전환 어미에서 절을 나눈 뒤 띄어쓰기를 정규화한다.
_CLAUSE_BOUNDARY = re.compile(r"[.!?,;。！？\r\n]+|(?<=[가-힣])(?:(?<!까)지만|는데|으나|으며)\s+(?=[가-힣])")
_WORKPLACE = re.compile(r"입사|채용|사장|회사|직장|알바|일하|근무|출근|재직")
_WORK_TERMS = re.compile(r"근로계약|근로조건|일하기로한조건|일할조건|근무조건|일하는조건|일하기로한시간")
_WRITTEN = re.compile(r"종이|파일|서면|문서|계약서|사본|메일|글로|적힌")
_NOT_DELIVERED = re.compile(r"받은적[이가]?없|받지못|못받|안받|안[줬줘주]|주지않|준적[이가]?없|말로만[알얘들]")
_OTHER_DOCUMENT = re.compile(r"(?:임금|급여|월급)(?:명세서|내역서)|이직확인서|재직증명서|경력증명서")

_STILL_EMPLOYED = re.compile(r"재직중|(?:아직|지금도|계속)(?:은|도|그회사에)?(?:일하|다니|근무|출근)|퇴사(?:는)?(?:안했|하지않|전)")
_ALREADY_LEFT = re.compile(r"퇴사했|퇴직했|그만뒀|그만둔뒤|퇴사(?:한)?(?:후|뒤)")
_UNPAID_WAGES = re.compile(r"(?:월급|급여|임금)(?:날|일|통장에)?[이가은는을를]?(?:밀렸|안들어|안나왔|안나와|못받|못들어|받지못|미지급)")
_PAYDAY_PASSED = re.compile(r"(?:월급날|급여일|지급일|월급주기로한날)[이가은는]?(?:이미)?(?:지났|넘었)")
_NO_DEPOSIT = re.compile(r"돈[이가은는]?안들어|입금(?:이|은|도)?(?:아직)?(?:안|없)|통장에(?:아직)?(?:안|없)")
_FORMER_EMPLOYER = re.compile(r"(?:이전|예전|전)(?:회사|직장|사업장)")
_WAGE_INTEREST_OR_LIMITATION = re.compile(r"지연이자|체불이자|소멸시효|임금시효")
_OTHER_WAGE_ISSUE = re.compile(rf"{_WAGE_INTEREST_OR_LIMITATION.pattern}|퇴직(?:한)?(?:후|뒤)|"
                               rf"{_FORMER_EMPLOYER.pattern}")
_AFTER_LEAVING = re.compile(r"(?:퇴직|퇴사)(?:한)?(?:후|뒤)|(?:퇴직|퇴사)하고나서|그만둔(?:날)?(?:후|뒤)")
_FINAL_PAY_SETTLEMENT = re.compile(r"정산|청산|(?:14일|십사일|보름)(?:안에|이내에?)?.{0,8}(?:지급|줘|주어|받)")
_OTHER_SETTLEMENT = re.compile(r"퇴직금(?:만|계산|지급|정산)|(?:새|지금다니는|현재다니는|현)(?:회사|직장|사업장)")

_DISMISSAL = re.compile(r"해고|잘렸|짤렸|그만나오|(?:오늘|내일)까지만(?:일하|나오)라|"
                        r"(?:오늘|내일)부터(?:는)?(?:출근하지|나오지)말")
_LATE_NOTICE = re.compile(r"갑자기|당일(?:에)?(?:처음|통보)|(?:어제|오늘)(?:에)?처음(?:으로)?|"
                          r"미리(?:는)?(?:알려주지않|알려준적없|안알려|말해주지않|말이없|통보(?:가)?없)|"
                          r"사전에(?:알려주지않|말(?:이)?없|통보(?:가)?없)")
_OTHER_DISMISSAL_ISSUE = re.compile(
    r"휴업수당|다시(?:출근|근무)하기로|부당해고.{0,30}구제신청|"
    r"해고예고수당[은는을를]?(?:이미)?(?:받았|받은)|"
    r"(?:한달|30일|삼십일)전[에은]?(?:이미|미리)?(?:예고|통보)[을를]?(?:받았|받은)|"
    r"서면(?:으로)?(?:해고)?통지.{0,12}(?:근거만|여부만)"
)


def _missing_work_terms(clause: str) -> bool:
    for match in _NOT_DELIVERED.finditer(clause):
        subject = clause[:match.start()]
        if _WORK_TERMS.search(subject) and _WRITTEN.search(subject) and not _OTHER_DOCUMENT.search(subject):
            return True
    return False


def _unpaid_final_wages(clauses: list[str]) -> bool:
    for index, clause in enumerate(clauses):
        if not (_FORMER_EMPLOYER.search(clause) and _UNPAID_WAGES.search(clause)) or _OTHER_SETTLEMENT.search(clause):
            continue
        # 퇴직 후 정산 문의는 체불을 설명한 절이나 바로 다음 절에서만 연결한다.
        if any(_AFTER_LEAVING.search(context) and _FINAL_PAY_SETTLEMENT.search(context)
               and not (_OTHER_SETTLEMENT.search(context) or _WAGE_INTEREST_OR_LIMITATION.search(context))
               for context in clauses[index:index + 2]):
            return True
    return False


def preferred_articles(question: str) -> tuple[str, ...]:
    """현재 질문의 정황을 바탕으로 공식 조회에서 우선 확인할 조문을 반환한다."""
    text = compact(question)
    if not _WORKPLACE.search(text):
        return ()
    clauses = [compact(clause) for clause in _CLAUSE_BOUNDARY.split(unicodedata.normalize("NFKC", question))]
    articles = []
    if any(_missing_work_terms(clause) for clause in clauses):
        articles.append("제17조")
    if _unpaid_final_wages(clauses):
        articles.append("제36조")
    if (_STILL_EMPLOYED.search(text) and not (_ALREADY_LEFT.search(text) or _OTHER_WAGE_ISSUE.search(text))
            and any(_UNPAID_WAGES.search(clause) or (_PAYDAY_PASSED.search(clause) and _NO_DEPOSIT.search(clause))
                    for clause in clauses)):
        articles.append("제43조")
    if (not _OTHER_DISMISSAL_ISSUE.search(text)
            and any(_DISMISSAL.search(clause) and _LATE_NOTICE.search(clause) for clause in clauses)):
        articles.append("제26조")
    return tuple(articles)
