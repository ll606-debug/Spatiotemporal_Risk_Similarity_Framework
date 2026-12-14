# Paper_ReveiwComments.docx — Parsed Review Comments

Source: `C:\Users\LANKM9\Downloads\MajorProject-main\MajorProject-main\Paper_ReveiwComments.docx`

Author `RSP:` / `Task:` notes are listed separately; they are not reviewer comments.


## Editor

### ED-1 → maps to `ED-1`

**Review comment (portal, cleaned)**

We invite you to revise your paper, carefully addressing the comments from the reviewers and the editor. Please ensure the results are accurately reported, any overstated conclusions are rewritten and the limitations of the work fully explained. When your revision is ready, please submit the updated manuscript and a point-by-point response. This will help us move to a swift decision.

### ED-2 → maps to `ED-2`

**Review comment (portal, cleaned)**

Please note that if your manuscript uses any custom or bespoke computational tool or code, or reports a new algorithm, tool, software, or a pipeline (even if individual components are not new), the underlying code must be deposited in a recognised DOI-assigning repository (e.g. zenodo) and linked either from Methods or a dedicated Code Availability section.

### ED-3 → maps to `ED-3`

**Review comment (portal, cleaned)**

After careful evaluation by the editors and reviewers, we regret to inform you that the manuscript requires major revision before it can be considered further for publication. The reviewers have raised several substantive concerns that must be addressed thoroughly. We invite you to revise the manuscript accordingly and resubmit it along with a detailed point-by-point response to each reviewer comment within the requested timeframe. We hope you will find the reviewers' comments constructive and useful in strengthening your work.

### ED-4 → maps to `ED-4`

**Review comment (portal, cleaned)**

The original submitting author must upload a point-by-point response to the comments as a PDF file. This must include a description of any additional experiments that were carried out and a detailed rebuttal of any criticisms or requested revisions that you disagreed with. Any files (including the manuscript) that have changed based on the comments will also need to be uploaded again. Do not include tracked changes in your manuscript file. If you need to upload a marked-up version of the revised manuscript with the changes highlighted you can upload it on the related file section.


## Reviewer 1

### R1-G

**Review comment (portal, cleaned)**

The manuscript presents a comprehensive educational decision-support framework integrating spatiotemporal institutional data, a composite Academic Risk Index, machine-learning forecasting, similarity-based benchmarking, What-If scenario analysis, and LLM-driven intervention recommendations.
The research addreb nn sses a meaningful problem in educational analytics. In particular, the attempt to connect predictive modeling with institutional benchmarking and actionable decision support is valuable. The use of multi-year educational datasets and the inclusion of geographic and subgroup information are also positive aspects of the work.
However, several important issues concerning methodological validity, experimental evaluation, and the interpretation of results must be resolved before the manuscript can be considered for publication.
I recommend major revision, with particular attention to the following concerns.

### R1-M1 → maps to `ATT-A-M1`

**Review comment (portal, cleaned)**

1. Clarify and validate the Academic Risk Index (Page 9, Equation 1). The authors should provide a more rigorous explanation of the construction of the Academic Risk Index. The normalization procedures for all variables should be explicitly defined, and the selection of weights should be justified. Because dropout and retention indicators are included in the risk index and are also used to optimize its weights, the authors should address the potential circularity in the validation process. Independent validation using outcomes not incorporated into the index, together with sensitivity analyses of alternative weighting schemes, is strongly recommended.

**Author notes in portal doc (not reviewer text)**

- RSP:Ablation of the attributes used in calculating ARI is may needed here? We can project that as well here. RSP: Normalization is already done by normalizing them to 100 for all the actual scores. Actually we have taken up the percentile for each score and used it in that formula. We need to elaborate how that percentile is used. Regarding using the retention and the dropout and location information in the risk index needs to be more clarified. We are not reusing we are using the risk index as well in the similarity measure so that we can get  most similar group of school to have more clear achievable targets. Task: need to elaborate the percentile calculations and how and why these risk index using the drop and retention and location data.

### R1-M2 → maps to `ATT-A-M2`

**Review comment (portal, cleaned)**

2. Resolve the inconsistency in the What-If analysis (Pages 14–15, Table 9). The manuscript states that the Academic Risk Index remains unchanged when variables such as SAT scores and participation rates are modified during scenario analysis. However, these variables are components of the risk-index formula. The authors should clarify whether the reported risk score represents a fixed baseline indicator or a scenario-dependent estimate. If the aim is to estimate changes in institutional risk, the index should be recalculated using the modified scenario inputs. If the baseline score is intentionally held constant for reference, it must be explicitly labeled and should not be interpreted as evidence that institutional risk remains unchanged following hypothetical improvements. The corresponding experimental results and interpretations should be revised.

**Author notes in portal doc (not reviewer text)**

- RSP:ARI is made as constant but in other cases it shown to update ARI?controversial one on ARI update and constant.

### R1-M3 → maps to `ATT-A-M3`

**Review comment (portal, cleaned)**

3. Strengthen the mathematical formulation and evaluation of the similarity measure (Page 13, Equation 3). The proposed similarity score combines location, dropout, and retention characteristics. The authors should clarify how these variables are normalized and how location similarity is defined. Furthermore, the temporal component of the proposed spatiotemporal similarity measure is not sufficiently explicit. A comparative evaluation against conventional matching or similarity methods is necessary to demonstrate whether the proposed approach identifies meaningfully comparable institutions and produces more informative benchmark targets.

**Author notes in portal doc (not reviewer text)**

- RSP:ARI is made as constant but in other cases it shown to update ARI?controversial one on ARI update and constant. need to check how to prove simulated improvements are achievable through the proposed policiesclearly distinguish hypothetical scenario exploration from evidence-based policy impact prediction.

### R1-M4 → maps to `ATT-A-M4`

**Review comment (portal, cleaned)**

4. Improve the description of the integrated dataset and preprocessing procedures (Pages 5–7). The manuscript should report the number of unique institutions, campus-year observations, and subgroup records retained after merging the different datasets. The authors should also provide the data integration rules, missing-value treatment, imputation procedures, and handling of suppressed records. The definition and interpretation of grade-level retention should be checked against the original data source. The authors should clarify how changes in assessment criteria across years were handled.

**Author notes in portal doc (not reviewer text)**

- RSP:Dataset consolidation and how the data is cleansing is done need to be explained.

### R1-M5 → maps to `ATT-A-M5`

**Review comment (portal, cleaned)**

5. Strengthen the forecasting evaluation (Pages 12–14, Tables 6–7). The manuscript should provide complete implementation details for all prediction models, including KNN-based methods. The temporal training, validation, and testing procedures should be described sufficiently to demonstrate that information from the test period was not used during preprocessing or model development. Appropriate forecasting baselines should be included. The uniform ±20-point accuracy threshold should be reconsidered, particularly for ACT scores, where this threshold is too broad to provide a meaningful measure of predictive accuracy. The authors should prioritize appropriate error metrics and provide uncertainty estimates or suitable statistical comparisons where model superiority is claimed.

**Author notes in portal doc (not reviewer text)**

- RSP:We need to explicitly mention that training data does include the 2014 data as that is used for the testingAnd why KNN is worse for ACT predictions? Identical ±20-point accuracy
Error metric comparison in the model comparison

### R1-M6 → maps to `ATT-A-M6`

**Review comment (portal, cleaned)**

6. Provide empirical validation of the similarity-based benchmarking mechanism (Pages 13–18). The manuscript assumes that institutions with similar risk characteristics provide realistic performance targets. This assumption requires independent empirical support. The authors should compare the proposed approach with conventional institutional benchmarking methods and assess whether the resulting peer groups offer improved predictive or benchmarking validity. The relationship between the similarity-based benchmarking module and the KNN forecasting models should also be clarified.

**Author notes in portal doc (not reviewer text)**

- RSP:ARI is made as constant but in other cases it shown to update ARI?controversial one on ARI update and constant. need to check how to prove simulated improvements are achievable through the proposed policiesclearly distinguish hypothetical scenario exploration from evidence-based policy impact prediction

### R1-M7 → maps to `ATT-A-M7`

**Review comment (portal, cleaned)**

7. Clarify the scientific interpretation of What-If scenarios (Pages 14–18). The current manuscript occasionally interprets changes in hypothetical input values as potential policy effects. The authors should clearly distinguish user-defined scenario assumptions, arithmetic recalculations, predictive model outputs, and empirically estimated intervention effects. Without a causal identification strategy or validated intervention model, the What-If Engine should be presented as a scenario-exploration tool rather than a system capable of establishing causal policy impacts. Any numerical expected intervention effects that are not empirically justified should be removed or explicitly identified as hypothetical targets.

**Author notes in portal doc (not reviewer text)**

- RSP:ARI is made as constant but in other cases it shown to update ARI?controversial one on ARI update and constant. need to check how to prove simulated improvements are achievable through the proposed policiesclearly distinguish hypothetical scenario exploration from evidence-based policy impact prediction

### R1-M8 → maps to `ATT-A-M8`

**Review comment (portal, cleaned)**

8. Strengthen the evaluation of LLM-driven agents (Pages 19–24, Tables 14–18). The evaluation of Gemini, Groq, Copilot, and ChatGPT requires a more transparent and reproducible protocol. The authors should specify the model versions, prompts, generation settings, number of evaluated scenarios, evaluation criteria, and scoring procedures. The use of independent educational experts and predefined evaluation rubrics is strongly recommended. Where multiple evaluators are involved, inter-rater reliability should be reported. The authors should also evaluate factual accuracy, consistency, feasibility, and unsupported recommendations across representative scenarios. Conclusions regarding the superiority of individual LLM systems should be limited to what the evaluation evidence supports.

**Author notes in portal doc (not reviewer text)**

- RSP:how  ChatGPT a perfect overall score of 5/5 without adequately specifying the evaluation procedure, the number and expertise of evaluatorsshould provide the complete prompts, model configurations, evaluation sample sizes, repeated-run results, and a more objective evaluation protocol preferably involving educational domain experts.

### R1-M9 → maps to `ATT-A-M9`

**Review comment (portal, cleaned)**

9. Add controlled comparisons or ablation experiments. Since the principal contribution of this manuscript lies in integrating multiple analytical components, the authors should provide evidence that the integrated framework offers advantages over simpler alternatives. For example, comparisons among a forecasting-only framework, forecasting with similarity-based benchmarking, and the full LLM-assisted framework would help establish the contribution of each module. The evaluation should use clearly defined and independently assessed performance criteria.

**Author notes in portal doc (not reviewer text)**

- RSP:ablation among the below ones
Risk Index, similarity-based benchmarking, What-If Engine, and LLM recommendation component

### R1-M10 → maps to `ATT-A-M10`

**Review comment (portal, cleaned)**

10. Reconsider claims regarding intervention effectiveness and educational decision quality. The manuscript provides several recommendations with specific numerical improvement targets, including changes in readiness and dropout indicators. The authors should clarify whether these figures are derived from historical evidence, predictive models, expert assumptions, or illustrative scenarios. Claims of actual improvement in educational outcomes should only be made when supported by appropriate empirical evidence. If real-world intervention evaluation is outside the scope of this study, the manuscript should explicitly limit its conclusions to the demonstrated analytical and decision-support capabilities of the prototype.

**Author notes in portal doc (not reviewer text)**

- RSP:how  ChatGPT a perfect overall score of 5/5 without adequately specifying the evaluation procedure, the number and expertise of evaluatorsshould provide the complete prompts, model configurations, evaluation sample sizes, repeated-run results, and a more objective evaluation protocol preferably involving educational domain experts.

### R1-M11 → maps to `ATT-A-M11`

**Review comment (portal, cleaned)**

11. Address subgroup fairness and potential bias. The manuscript analyzes risk across demographic, geographic, and socioeconomic groups. The authors should discuss possible differences in data completeness, subgroup composition, and assessment participation, as well as the implications of using group characteristics in risk assessment. Where feasible, subgroup-specific predictive performance and robustness should be reported.

**Author notes in portal doc (not reviewer text)**

- RSP:we need to provide the sub group analysis and mention about the subgroup data that is taken from the original dataset and we used it on analysis

### R1-M12 → maps to `ATT-A-M12`

**Review comment (portal, cleaned)**

12. Improve reproducibility and research transparency. The manuscript should provide sufficient materials to reproduce the principal results. These should include data-processing procedures, risk-index calculations, similarity algorithms, forecasting model configurations, and LLM evaluation materials. The Data Availability and Code Availability statements should be reviewed to ensure consistency with the journal's requirements.

**Author notes in portal doc (not reviewer text)**

- RSP:we need to provide the sub group analysis and mention about the subgroup data that is taken from the original dataset and we used it on analysisalso need to provide the code used to analyze

### R1-m1 → maps to `ATT-A-m1`

**Review comment (portal, cleaned)**

Please check the consistency of risk-tier classifications in Table 5, as several assignments appear inconsistent with the stated thresholds.

### R1-m2 → maps to `ATT-A-m2`

**Review comment (portal, cleaned)**

Please ensure that all mathematical variables, percentage scales, and units are consistently defined.

### R1-m3 → maps to `ATT-A-m3`

**Review comment (portal, cleaned)**

The terminology used for student retention, dropout, institutional risk, and educational readiness should be standardized.

### R1-m4 → maps to `ATT-A-m4`

**Review comment (portal, cleaned)**

Please revise the literature review to distinguish existing techniques from the specific contribution of the integrated framework.

### R1-m5 → maps to `ATT-A-m5`

**Review comment (portal, cleaned)**

Several tables and figures would benefit from clearer explanations, complete captions, and methodological details.

### R1-m6 → maps to `ATT-A-m6`

**Review comment (portal, cleaned)**

The manuscript contains unresolved LaTeX template text, formatting inconsistencies, repetitive expressions, and grammatical errors. Careful language editing is recommended.

### R1-m7 → maps to `ATT-A-m7`

**Review comment (portal, cleaned)**

The Abstract and Conclusion should be revised to avoid claims of demonstrated effectiveness that exceed the scope of the reported experiments.

### R1-F → maps to `ATT-A-F`

**Review comment (portal, cleaned)**

Final Assessment The manuscript presents a potentially useful integrated framework for educational analytics and institutional decision support. However, its principal methodological contributions require stronger validation, and several important experimental claims need to be reconsidered. I encourage the authors to prioritize correcting the risk-index and scenario-analysis inconsistencies, independently validating the similarity-based benchmarking method, strengthening the forecasting and LLM evaluations, and improving reproducibility. A revised manuscript should clearly distinguish validated empirical findings from proposed capabilities and hypothetical policy scenarios. A major revision is necessary before the manuscript can be reconsidered for publication. The final assessment will depend on whether the revised methodology and additional evidence adequately address these concerns.


## Reviewer 2

### R2-1 → maps to `R2-1`

**Review comment (portal, cleaned)**

1. Section 5.1 describes the weights as chosen empirically by maximising correlation with observed dropout and retention — yet these are also the two highest-weighted terms (0.23 + 0.19). The index is thus partly a re-expression of the outcomes it is later used to analyse, so Table 5's finding that Economically Disadvantaged, Title1 and Hispanic groups show the highest modelled risk follows substantially from construction, as do the recommendations in Tables 10-11. It would strengthen the paper considerably to (i) report the weights and group rankings obtained with dropout and retention removed, (ii) show how sensitive the rankings are to the weighting scheme, and (iii) confirm that the weight search was performed on a partition disjoint from the 2024 records used in Phase 2. I also note that retention enters Eq. (1) with a positive sign; a brief justification would help.

### R2-2 → maps to `R2-2`

**Review comment (portal, cleaned)**

2. Phase 5 in Section 4.1 is described as recomputing "updated risk scores," but Tables 9, 12 and 13 all report an unchanged risk score despite TSI readiness moving from 14.6% to 50% and participation from 100% to 50%. The manuscript interprets this constancy as evidence of "persistent subgroup-level risk drivers." Since the authors' own Summary of Main Decision notes that "the risk score must be recalculated from the scenario values," I suspect this reflects a current implementation limitation rather than a substantive finding. Either implementing genuine recomputation of Eq. (1) from the scenario values, or describing the behaviour accurately and softening the interpretation, would resolve this.

### R2-3 → maps to `R2-3`

**Review comment (portal, cleaned)**

3. For the same campus (441165), retention is 1.10 in Table 6, while the What-If scenario describes it falling "from 10.6 to 3," and the Table 3 sample campus shows retention between 0.0 and 0.2 throughout. These values are mutually irreconcilable, and none is a plausible retention rate. Similarly, location appears to be an integer campus-type code (11, 13, 42) that is inserted into Eq. (1) as (1 − location/100), which is hard to interpret. In Eq. (3), the similarity score also weights a categorical location match (0-1) together with raw percentage-point differences in dropout and retention, and the resulting scores in Fig. 3 span only 0.895-1.000, suggesting limited discrimination. It would help to document one definition, unit and range per variable, normalise the similarity components to a common scale, and report the resulting spread.

### R2-4 → maps to `R2-4`

**Review comment (portal, cleaned)**

4. KNN_Euclidean attains R² of 0.87-0.90 against 0.70-0.72 for Random Forest and XGBoost, yet no KNN feature space, k, or neighbour-sampling procedure is specified in Section 4 — and since the same KNN is used in Phase 4 for peer-campus identification, it would help to confirm the campus identifier is not part of the feature vector. The supporting evidence for the "similarity models are more accurate" conclusion also rests on Table 6, a single campus with seven rows, whose "Benchmark" column contains what appear to be column-header fragments ("2223"). Table 7 also reports single point estimates without variability. For a lag-based forecasting task, I would suggest including the natural reference baseline (next year's value equals this year's), since this is important context for interpreting R² = 0.90.

### R2-5 → maps to `R2-5`

**Review comment (portal, cleaned)**

5. Tier 1 is defined as above 55, yet "All Students" is labelled Tier 1 with scores of 49.83 and 50.62; "Male," "Not Dyslexia" and "Not EB EL" are labelled Tier 3 although all their values exceed 48. Please reconcile the labels with the thresholds and state the rule actually applied. A related point concerns the "Accuracy (±20 points)" column in Table 7: because the band is fixed while target scales differ substantially, it yields 100.0% for both ACT targets but 42.96% for Total SAT, so the apparent model ordering is partly an artefact of the band width. A scale-appropriate tolerance or a scale-free measure per target would be more informative.


## Reviewer 3

### R3-G → maps to `ATT-B-G`

**Review comment (portal, cleaned)**

Attachment(s):
Download  attachment 1
Reviewer Comments
Overall assessment
The manuscript reflects substantial effort in integrating educational data and developing a system prototype. Nevertheless, important issues remain in risk-index handling, the distinction between target scenarios and policy effects, the basis for intervention-effect claims, risk classification, and LLM/agent evaluation. These issues affect the credibility of the central conclusions and require substantial revision and additional validation before acceptance.

### R3-1 → maps to `ATT-B-1`

**Review comment (portal, cleaned)**

Section 4.1, under “Phase 5: What-If Engine”, states that the system recomputes risk scores, whereas the statement immediately before Phase 5 in Section 5.2 explicitly says that the Risk Index remains unchanged under the predicted scenario. In Table 9, SAT Math increases from 496 to 516, but the risk score remains 40.72. The Phase 5 “Interpretation” paragraph in Section 5.2 and “Insights from the What-If Engine” in Section 6 link the absence of risk reduction to persistent subgroup disparities. “Interpretation of the Academic Risk Index” in Section 6 also uses What-If outputs to support an interpretation of persistent structural disparities. If the score is held fixed by design, however, its invariance is an implementation outcome, not empirical evidence that structural risk persists or that the composite index is valid. Please reconcile the methodological description with the implementation and clarify whether the displayed value is a fixed baseline reference or a scenario-dependent risk estimate. For a scenario-dependent estimate, recompute the index using the stated formula and report component-level changes and sensitivity analyses. For a fixed reference, label it accordingly and withdraw educational conclusions derived from its invariance.

### R3-2 → maps to `ATT-B-2`

**Review comment (portal, cleaned)**

Tables 12–13 in Section 5.2 directly set ACT scores to 25 and SAT ERW and Math scores to 542, while also modifying some participation and benchmark-attainment rates. Tables 14–15 subsequently interpret these scenario inputs as improvements in readiness, equity, and longer-term outcomes. Assuming that an outcome has improved is fundamentally different from estimating how much a policy will improve that outcome. The manuscript does not sufficiently establish a validated mechanism linking specific interventions to outcome changes. The evidence therefore supports target-based scenario exploration rather than policy-effect estimation. Although the paragraph immediately before “LLM Evaluation Protocol” in Section 5.2 explicitly acknowledges this limitation, the descriptions of policy-simulation capabilities in the Abstract and Sections 6–7 do not consistently make this boundary explicit. Please distinguish user-specified targets, model predictions, and derived quantities, and document the computations performed. Claims of policy-effect simulation require an appropriate causal identification strategy or a validated intervention-response model, with assumptions and uncertainty reported. Otherwise, describe the module as a scenario-exploration tool and narrow the claims throughout the manuscript.

### R3-3 → maps to `ATT-B-3`

**Review comment (portal, cleaned)**

Tables 10–11 in Section 5.2 include quantified recommendations such as readiness gains of 10 or 15 percentage points within one year and reductions of 0.1–0.2 in risk-category scores. Figure 7 in Section 8 additionally shows an expected 10-point reduction in the overall Risk Index within one academic year. The corresponding estimation, calibration, or empirical evidence is not provided. Moreover, Table 8 in Section 5.2 describes an ACT score of 25 as “perfect 25.00”, although the maximum ACT score is 36. This indicates insufficient domain-level verification of at least some generated content. Such outputs may be reported as objects of study, but should not be treated as validated effect estimates or evidence of system effectiveness. Please provide traceable evidence, applicability conditions, and uncertainty for quantified effects. Unsupported numbers should be removed or explicitly labeled as unvalidated illustrations rather than estimates. Correct and analyze the ACT scoring error, evaluate factual consistency and unsupported numerical claims, and describe the verification mechanisms applied before recommendations are presented for policy use.

### R3-4 → maps to `ATT-B-4`

**Review comment (portal, cleaned)**

The text defines high risk as above 55, moderate risk as 48–55, and lower risk as below 48. However, Table 5 classifies All Students, with rural/urban scores of 49.83/50.62, as high risk (Tier 1). It classifies Not Dyslexia, with scores of 48.65/49.59, and Not EB EL, with scores of 48.31/48.19, as lower risk (Tier 3). Under the stated thresholds, all of these values fall within the moderate-risk range. These discrepancies can affect intervention prioritization and should not be dismissed as inconsequential presentation errors. Please specify the classification rule and boundary conditions, regenerate labels using a single consistent rule, verify agreement between code and text, and reassess all priorities and recommendations that depend on the risk tiers. If another classification criterion was used in the table, define and justify it explicitly.

### R3-5 → maps to `ATT-B-5`

**Review comment (portal, cleaned)**

Table 16 presents a clear ranking and awards ChatGPT 5/5 on every dimension. However, the manuscript does not adequately report evaluator numbers and expertise, blinding, scoring anchors, inter-rater agreement, the number of independent scenarios, or repeated-run results. Claims about stability and practical usefulness also lack corresponding quantitative evidence. The comparison labels mix products, platforms, and model families (ChatGPT, Copilot, Gemini, and Groq); the footnotes provide some clues but do not fully specify the experimental configurations. The evidence currently supports an exploratory case comparison rather than general conclusions about model superiority. Tables 17–18 provide qualitative alignment judgments and output examples rather than a substitute for a defined scoring and repeated-run protocol. “Reproducibility of LLM Evaluation” asserts consistency across repeated evaluations but does not report corresponding run counts or outcome distributions. Please report the actual model identifiers/versions, access methods, system and user prompts, sampling settings, tool access, execution dates, scenario-selection procedure, and repetition counts. Provide predefined scoring criteria, evaluator information, blinding and agreement analyses, and scenario-level results with uncertainty. If these cannot be supplied, restrict the ranking claims to the cases actually presented.

### R3-6 → maps to `ATT-B-6`

**Review comment (portal, cleaned)**

The evidence more strongly supports an analytics pipeline augmented with LLMs than a validated agent-based decision-support system. Naming analytical stages "agents" does not by itself establish reliable tool use, task coordination, state transfer, or decision-making capability. This is not a requirement for complex autonomous loops; rather, agent-related claims should match observable and reproducible mechanisms. The reference to LLM fallback failures requiring correction in the paragraph immediately before “LLM Evaluation Protocol” in Section 5.2 further highlights the need for transparent implementation and evaluation of error handling. Please clarify at least the following and align the system terminology and contribution claims accordingly: (1) Numerical provenance and responsibilities: identify values supplied by users, deterministic code, predictive models, or LLMs, and distinguish baselines, targets, predictions, and validated effect estimates. (2) Agent execution: specify inputs and outputs, callable tools and interfaces, state and memory if used, handoffs, triggering and termination conditions, and human-review points. (3) Failure handling and traceability: explain how failed calls, invalid structured outputs, unsupported numbers, and domain errors are detected, logged, and handled, including whether fallback changes output provenance or validity. (4) Incremental value: under matched data and tasks, compare with a non-LLM analytics pipeline, template/rule-based reporting, and a single LLM call to establish measurable gains in accuracy, usefulness, or efficiency; report cost and latency where relevant.

### R3-7 → maps to `ATT-B-7`

**Review comment (portal, cleaned)**

To improve reproducibility and facilitate independent validation, please make the source code publicly available in a GitHub repository, including data preprocessing, risk-index computation, forecasting, scenario analysis, and LLM/agent orchestration. The repository should provide the prompts, model configurations, dependency specifications, and instructions needed to reproduce the reported results, preferably with a versioned release corresponding to the manuscript. Where legally and ethically permissible, please also provide anonymized or appropriately de-identified data, with safeguards against re-identification and compliance with applicable data-sharing restrictions. If the processed data cannot be released, please provide synthetic or non-sensitive example data and instructions for obtaining and reconstructing the analysis dataset from the public sources.


## Reviewer 4

### R4-G → maps to `R4-G`

**Review comment (portal, cleaned)**

The manuscript proposes a six-phase decision-support pipeline for institution-level educational analytics, built on public data merged with a rural/urban location attribute for 2016–2024. The phases are.The authors also compare four LLM services on two scenarios and rate their outputs qualitatively.The contribution is mainly the integration of standard components, and several of those components are not methodologically sound as presented.Specifically, the risk index weights are fitted in a circular way. The risk score is held constant in the What-If scenarios, and the resulting unchanged score is then interpreted as a substantive finding. The similarity benchmarking is not evaluated. The forecasting evaluation lacks basic baselines and uses an uninformative accuracy metric. The LLM evaluation rests on two scenarios with an unspecified rating procedure.The presentation also needs substantial revision.Overall recommendation: Reject, with encouragement to resubmit after the core methodological issues are resolved.

### R4-S → maps to `R4-S`

**Review comment (portal, cleaned)**

Strengths
S1. Moving from student-level prediction to institution-level decision support is useful, and contextual peer benchmarking is better motivated than comparison to statewide averages.S2. The data are public, multi-source, and span nine years, which in principle supports reproducibility and temporal analysis.S3. The Phase 2 analysis by subgroup and location (Table 5) illustrates why aggregate averages hide heterogeneity, and the authors interpret it with appropriate caution.

### R4-W1 → maps to `R4-W1`

**Review comment (portal, cleaned)**

W1. The weights are chosen to maximize Spearman correlation with dropout and retention, which are themselves the two highest-weighted inputs. High correlation is guaranteed by construction and says nothing about validity.

### R4-W2 → maps to `R4-W2`

**Review comment (portal, cleaned)**

W2. The What-If engine does not propagate changes into the risk score. The authors deliberately hold the risk index fixed, then interpret the unchanged score as evidence of “persistent subgroup-level risk drivers” (Phase 5 and Discussion). This is an artifact of the design, not a finding.

### R4-W3 → maps to `R4-W3`

**Review comment (portal, cleaned)**

W3. No evaluation of the similarity benchmarking. It is listed as one of four evaluation perspectives but is never assessed. The weights (0.33/0.33/0.34) are said to give the best results without stating the criterion.

### R4-W4 → maps to `R4-W4`

**Review comment (portal, cleaned)**

W4. Weak forecasting evaluation. There is no persistence baseline. Also, the KNN models, which perform best, are not described in the methods.

### R4-W5 → maps to `R4-W5`

**Review comment (portal, cleaned)**

W5. The LLM comparison is unrigorous. It covers two scenarios for a single campus, with no stated raters, rubric, prompts, decoding settings, or agreement measures.

### R4-D1.1 → maps to `R4-D1.1`

**Review comment (portal, cleaned)**

Data and preprocessing:
Table 2 lists five datasets, but Phase 1 describes three, and Fig. 1 shows SAT, ACT, and TSI only. Please reconcile, and report how many campuses survive the merge each year, along with the share of missing or masked values per variable.

### R4-D1.2 → maps to `R4-D1.2`

**Review comment (portal, cleaned)**

Data and preprocessing:
Table 3 shows identical SAT values in 2016, 2017, 2020, and 2021, and again for 2022–2024. This looks like forward filling, imputation, or a merge error. If values were imputed, the forecasting targets are partly imputed too, which inflates performance. Please clarify.

### R4-D1.3 → maps to `R4-D1.3`

**Review comment (portal, cleaned)**

Data and preprocessing:
The definition of retention is confusing. TEA grade-level retention is the percentage of students held back. Please state the definition precisely, since the sign of its contribution to risk depends on it.

### R4-D1.4 → maps to `R4-D1.4`

**Review comment (portal, cleaned)**

Data and preprocessing:
The paper states the training set covers 2016–2023 and the test set 2024, but other passages refer to the dataset as 2016–2023. Please make this consistent.

### R4-D2.1 → maps to `R4-D2.1`

**Review comment (portal, cleaned)**

Risk Index: Eq. 1:
Terms such as (1 − sat_erw/100) only make sense if the inputs are percentiles, as the text states. Please define the percentile reference population (state, year, campus type).

### R4-D2.2 → maps to `R4-D2.2`

**Review comment (portal, cleaned)**

Risk Index: Eq. 1:
Please report the search procedure (grid, number of configurations, overfitting control) and a sensitivity analysis showing how campus rankings change under alternative weightings. Dropout and retention could be treated as external validation targets rather than as both inputs and targets.

### R4-D2.3 → maps to `R4-D2.3`

**Review comment (portal, cleaned)**

Risk Index: Eq. 1:
The temporal decline term needs a formal definition.

### R4-D2.4 → maps to `R4-D2.4`

**Review comment (portal, cleaned)**

Risk Index: Eq. 1:
Many groups appear only as complements (Not Foster Care, Not Homeless, and so on), presumably because the positive groups are masked for small counts. This should be stated, because these complements are close to “All Students” and add little information.

### R4-D3.1 → maps to `R4-D3.1`

**Review comment (portal, cleaned)**

Forecasting (Phase 3):
Please add a naive persistence baseline (next year equals this year) and a campus-mean baseline.

### R4-D3.2 → maps to `R4-D3.2`

**Review comment (portal, cleaned)**

Forecasting (Phase 3):
The KNN models are not described in the methods: features, k, how neighbours yield a prediction, and whether 2024 data from peer campuses leaks into the predictions. KNN outperforms the tree models by a wide margin on SAT but underperforms on ACT; this needs explanation. KNN-Jaccard appears in Table 6 but not Table 7.

### R4-D3.3 → maps to `R4-D3.3`

**Review comment (portal, cleaned)**

Forecasting (Phase 3):
Cross-validation is said to preserve institutional independence, yet the same campuses appear in both training and test sets. Please describe the fold construction, and whether it is temporal or grouped.

### R4-D3.4 → maps to `R4-D3.4`

**Review comment (portal, cleaned)**

Forecasting (Phase 3):
The Discussion claims that TSI readiness is less predictable, but no TSI results are reported in Table 7.

### R4-D4.1 → maps to `R4-D4.1`

**Review comment (portal, cleaned)**

Similarity benchmarking (Phase 4):
In Eq. 3, the dropout and retention differences need normalization, and the location similarity appears to be binary.

### R4-D4.2 → maps to `R4-D4.2`

**Review comment (portal, cleaned)**

Similarity benchmarking (Phase 4):
The text says peers are first sorted by the Risk Index and then by similarity, and elsewhere that they are sorted by ACT/SAT scores. Please give a precise algorithm.

### R4-D5.1 → maps to `R4-D5.1`

**Review comment (portal, cleaned)**

What-If and Intervention agents (Phases 5–6):
Please specify what the LLM actually computes. In Table 9, an SAT Math gain of 20 points yields a Total SAT gain of exactly 20 points, which is arithmetic rather than a model prediction, and TSI readiness is unchanged. Are the ML models re-run on modified inputs, or does the LLM only narrate?

### R4-D5.2 → maps to `R4-D5.2`

**Review comment (portal, cleaned)**

What-If and Intervention agents (Phases 5–6):
The scenarios in Tables 12–13 are arbitrary: every ACT subscore is set to 25, and participation is halved in Scenario One. Please justify them, or derive them from the peer benchmarks as the framework intends.

### R4-D6.1 → maps to `R4-D6.1`

**Review comment (portal, cleaned)**

LLM evaluation:
Please state who scored Table 16, how many raters there were, the rubric, and inter-rater agreement. The criteria listed in the Evaluation Protocol (Accuracy, Actionability, Context Awareness, Completeness, Consistency) do not match the columns of Table 16.

### R4-D6.2 → maps to `R4-D6.2`

**Review comment (portal, cleaned)**

LLM evaluation:
The reproducibility claim (consistency was maintained across repeated evaluations) needs quantification: the number of runs and a measure of agreement.

### R4-D6.3 → maps to `R4-D6.3`

**Review comment (portal, cleaned)**

LLM evaluation:
Hallucinations deserve systematic treatment. A factual-consistency check of outputs against inputs would be a natural, objective metric.

### R4-D6.4 → maps to `R4-D6.4`

**Review comment (portal, cleaned)**

LLM evaluation:
Tables 14–18 and the long recommendation lists in Section 5 reproduce LLM outputs at length and read as a policy memo. They should be condensed into results, with full outputs moved to supplementary material.


## Reviewer 5

### R5-1 → maps to `R5-1`

**Review comment (portal, cleaned)**

Recommendation: RejectThe manuscript presents an ambitious integration of institutional forecasting, similarity-based benchmarking, What-If analysis, and LLM-generated recommendations. However, the central LLM-related contribution is not supported by a scientifically valid or reproducible evaluation.

### R5-2 → maps to `R5-2`

**Review comment (portal, cleaned)**

Although four systems are presented as comparators, the comparison mixes consumer products, model families, and inference providers (ChatGPT, Copilot, Gemini, and Groq). The manuscript does not adequately report the exact model snapshots, access modes, complete prompts, decoding parameters, execution dates, number of repeated runs, or unabridged outputs. Consequently, the reported comparison cannot be independently reproduced.

### R5-3 → maps to `R5-3`

**Review comment (portal, cleaned)**

More importantly, the qualitative scores in Tables 16–18 lack a defensible evaluation protocol. The manuscript does not identify the evaluators, number of raters, domain expertise, blinding procedure, rating rubric, inter-rater reliability, or statistical analysis. Claims that one system is superior and that the outputs are consistent across repeated evaluations are therefore unsupported. The evaluation also lacks a non-LLM or rule-based baseline and does not include validation by educational administrators or domain experts.

### R5-4 → maps to `R5-4`

**Review comment (portal, cleaned)**

The selection of LLMs further weakens the claim of a contemporary LLM-driven framework. Some evaluated models are already substantially behind current frontier systems, while the manuscript does not explain why these particular versions constitute appropriate state-of-the-art baselines. Updating the model list alone, however, would not resolve the more fundamental deficiencies in experimental design.

### R5-5 → maps to `R5-5`

**Review comment (portal, cleaned)**

There are also serious internal inconsistencies. The What-If Engine changes variables that explicitly enter the Academic Risk Index, including achievement, participation, dropout, and retention, while holding the Risk Index constant. This contradicts the manuscript’s own formulation. The paper itself acknowledges that the risk score must be recalculated, LLM fallback failures remain unresolved, and intervention effects have not been evaluated using actual post-intervention data. Moreover, several numerical “expected effects” generated by the LLMs are presented without causal or empirical support.

### R5-6 → maps to `R5-6`

**Review comment (portal, cleaned)**

Finally, the construction and validation of the risk index appear circular because dropout and retention are both components of the index and outcomes used to select its weights. Some performance measures are also inappropriate—for example, accuracy within ±20 points is essentially non-discriminative for ACT outcomes.

### R5-7 → maps to `R5-7`

**Review comment (portal, cleaned)**

These issues affect the validity of the principal contributions rather than presentation alone. Addressing them would require redesigning and rerunning the LLM evaluation, reconstructing the What-If analysis, validating the risk index independently, and conducting domain-expert or field-based assessment. They therefore exceed the scope of a normal major revision.


## Reviewer 6

### R6-G → maps to `ATT-C-G`

**Review comment (portal, cleaned)**

This paper proposes a spatiotemporal risk similarity framework integrating machine learning and LLM-driven agents to support educational decision-making. The framework consists of six phases, including multi-source data integration, academic risk assessment, performance forecasting, similarity-based institutional benchmarking, What-If scenario analysis, and LLM-assisted intervention recommendations. The paper addresses an important problem in educational data analytics: supporting institutional decision-making beyond conventional academic performance prediction. The integration of risk assessment, institutional benchmarking, scenario analysis, and intervention recommendations is relevant to educational administrators and policymakers. The following are my concerns:

### R6-1 → maps to `ATT-C-1`

**Review comment (portal, cleaned)**

The primary contribution appears to be the integration of existing techniques rather than the development of a novel computational method. The individual components, including weighted risk scoring, conventional regression models, similarity-based retrieval, and LLM-generated recommendations, are relatively standard. Although system integration can constitute a valuable contribution, the manuscript does not sufficiently demonstrate what fundamentally new capabilities emerge from combining these components.

**Author notes in portal doc (not reviewer text)**

- RSP:Need to prove that the whatif analysis targeting the maximum goal based on the nearest similarity peer achievements is the correct way of getting immediate action or the steps to be taken to achieve the goals in a systematic and achievable way. But How that can be proved. How the Whatif analysis from this approach can be compared with that of from the recommendations when the Overall maximum achievable targets set. Need to check if we can run through the agents with these scenarios and get the comparison of those what if and the overall achievable targets and find out improvement by using these approaches.
Task1: running the whatiff analysis using agentic run and document the results and find out the significant achievements

### R6-2 → maps to `ATT-C-2`

**Review comment (portal, cleaned)**

The Academic Risk Index is central to the proposed framework, but its construction raises several concerns. The weights in Equation (1) are empirically selected to maximize correlations with institutional indicators, including dropout and retention rates. However, these same indicators are already incorporated into the risk index, potentially introducing circularity into the validation process. Furthermore, the normalization procedure, the treatment of geographic attributes, and the interpretation of the retention variable require clarification. The authors should provide sensitivity analyses, comparisons with alternative weighting strategies, and validation against independent educational outcomes.

**Author notes in portal doc (not reviewer text)**

- RSP:Normalization is already done by normalizing them to 100 for all the actual scores. Actually we have taken up the percentile for each score and used it in that formula. We need to elaborate how that percentile is used. Regarding using the retention and the dropout and location information in the risk index needs to be more clarified. We are not reusing we are using the risk index as well in the similarity measure so that we can get  most similar group of school to have more clear achievable targets. Task: need to elaborate the percentile calculations and how and why these risk index using the drop and retention and location data.

### R6-3 → maps to `ATT-C-3`

**Review comment (portal, cleaned)**

The similarity score in Equation (3) combines location, dropout, and retention using nearly equal weights. However, the manuscript provides insufficient justification for the selected attributes and weights. More importantly, the distance terms are not clearly normalized, potentially making the similarity measure sensitive to differences in variable scales. The spatial component is also largely limited to categorical geographic information, while the temporal dimension is not explicitly incorporated into the similarity equation. The authors should clarify why this measure constitutes a spatiotemporal similarity model and compare it against established similarity metrics or alternative institutional benchmarking approaches.

**Author notes in portal doc (not reviewer text)**

- RSP:As part of special dimensions we are using the location based similarity only instead of physical map location of different schools. But this geographical dimension is being analyzed in the upcoming work. For the temporal dimension we are already using the year wise results. The weights are being set by comparing the predicted dropout retention and the retention with the actual dropout retention and the retention data from the immediate next year. Task: we need to add the Geographical dimension in the future work and need provide more detailed information on how the weights are being calculated.

### R6-4 → maps to `ATT-C-4`

**Review comment (portal, cleaned)**

Although the paper reports forecasting results for several machine learning models, it does not provide a systematic evaluation of the overall decision-support framework. In particular, no ablation study is presented to quantify the individual contributions of the Risk Index, similarity-based benchmarking, What-If Engine, and LLM recommendation component. Consequently, it remains unclear whether the proposed integration significantly improves decision quality over simpler alternatives. The predictive evaluation also lacks confidence intervals or statistical significance testing. Additional details about hyperparameter optimization, preprocessing, and the temporal validation procedure would strengthen reproducibility.

### R6-5 → maps to `ATT-C-5`

**Review comment (portal, cleaned)**

5. Inconsistencies and limitations in the forecasting evaluation. Table 7 indicates that KNN-based methods substantially outperform the regression baselines for SAT prediction but perform worse for ACT prediction. These differences are not sufficiently analyzed, and the manuscript sometimes makes overly general claims regarding the superiority of similarity-based models. Furthermore, the use of an identical ±20-point accuracy threshold for SAT and ACT predictions is problematic because these examinations use substantially different scoring scales. This explains why ACT prediction accuracy is approximately 100% even when the models exhibit non-negligible prediction errors. The evaluation should employ scale-appropriate metrics and provide a more balanced interpretation of the results.

**Author notes in portal doc (not reviewer text)**

- RSP:ablation among the below ones
Risk Index, similarity-based benchmarking, What-If Engine, and LLM recommendation componentAnd why KNN is worse for ACT predictions? Identical ±20-point accuracy ?

### R6-6 → maps to `ATT-C-6`

**Review comment (portal, cleaned)**

One of the most significant concerns involves the What-If Engine. The manuscript describes this component as a policy simulation mechanism capable of estimating the effects of alternative educational interventions. However, the reported scenarios primarily involve manually modifying performance indicators and generating corresponding narratives. For example, Table 9 shows improvements in SAT participation and mathematics performance while the Academic Risk Score remains unchanged. This is inconsistent with the earlier description of the framework, in which changes in academic indicators should influence the composite risk assessment. Furthermore, no causal inference method, intervention effect estimation procedure, or empirical validation is provided to demonstrate that the simulated improvements are achievable through the proposed policies. The authors should clearly distinguish hypothetical scenario exploration from evidence-based policy impact prediction.

**Author notes in portal doc (not reviewer text)**

- RSP:ARI is made as constant but in other cases it shown to update ARI?controversial one on ARI update and constant. need to check how to prove simulated improvements are achieva43wzble through the proposed policiesclearly distinguish hypothetical scenario exploration from evidence-based policy impact prediction.

### R6-7 → maps to `ATT-C-7`

**Review comment (portal, cleaned)**

The evaluation of LLM-generated recommendations is not sufficiently rigorous. Tables 14–18 compare outputs from Gemini, Groq, Copilot, and ChatGPT, but the assessment primarily relies on qualitative judgments. For example, Table 16 assigns ChatGPT a perfect overall score of 5/5 without adequately specifying the evaluation procedure, the number and expertise of evaluators, or the criteria used to assign individual ratings. The paper also lacks a systematic analysis of hallucinations, factual consistency, recommendation validity, and inter-evaluator agreement. The authors should provide the complete prompts, model configurations, evaluation sample sizes, repeated-run results, and a more objective evaluation protocol, preferably involving educational domain experts.

**Author notes in portal doc (not reviewer text)**

- RSP:how  ChatGPT a perfect overall score of 5/5 without adequately specifying the evaluation procedure, the number and expertise of evaluatorsshould provide the complete prompts, model configurations, evaluation sample sizes, repeated-run results, and a more objective evaluation protocol preferably involving educational domain experts.
