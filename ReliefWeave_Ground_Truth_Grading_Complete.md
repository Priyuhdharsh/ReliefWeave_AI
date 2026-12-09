# ReliefWeave AI — Ground Truth Relevance Grading

## Relevance scale
- **0** — Not relevant
- **1** — Partially relevant
- **2** — Relevant

## Q001 — Food
**Query:** Where can disaster-affected families get food assistance?

| Chunk ID | Score | Reason |
|---|---:|---|
| `food_assistance_txt_000_414897fd6bf1` | 2 | Describes food distribution centres and designated relief centres. |
| `food_assistance_txt_001_81071e2f056a` | 2 | Explicitly says affected families can approach designated relief centres for food assistance. |

## Q002 — Shelter
**Query:** Where can disaster-affected families get emergency shelter assistance?

| Chunk ID | Score | Reason |
|---|---:|---|
| `shelter_assistance_txt_000_13b83f89dc6a` | 2 | Describes temporary shelters and contacting designated relief centres for shelter support. |
| `shelter_assistance_txt_001_8e2c57d99f75` | 1 | Mentions vulnerable groups needing additional assistance, but does not specify where to obtain shelter. |

## Q003 — Medical
**Query:** Where can families get medical assistance after a disaster?

| Chunk ID | Score | Reason |
|---|---:|---|
| `medical_assistance_000_01061e6c36a8` | 2 | Identifies emergency medical teams and temporary medical camps that provide healthcare support. |
| `medical_assistance_001_6c65ffebeb55` | 1 | Identifies priority groups for medical support, but does not specify where to get assistance. |

## Q004 — Water
**Query:** Where can disaster-affected families get clean drinking water?

| Chunk ID | Score | Reason |
|---|---:|---|
| `water_assistance_txt_000_cc5b8857644e` | 2 | States that water distribution centres provide safe drinking water to affected communities. |
| `water_assistance_txt_001_d68efea39b26` | 1 | Mentions water supply coordination and sanitation, but does not directly identify where families can obtain drinking water. |

## Q005 — Volunteer
**Query:** How can people volunteer to support disaster-affected families?

| Chunk ID | Score | Reason |
|---|---:|---|
| `volunteer_support_txt_000_ad9e7c17f64b` | 2 | Explains volunteer roles in distributing essential supplies, identifying needs, and supporting shelter activities. |
| `volunteer_support_txt_001_eaef56c387a2` | 1 | Explains the value of volunteer coordination, but does not describe how someone can join or volunteer. |

## Completion status
- Q001–Q005 reviewed.
- 10 of 10 chunks graded.
- No score of 0 was assigned because both chunks in each query's matching topic file contain at least some relevant information.
- These are topic-matched query/chunk judgments; unrelated-topic chunks were not graded against every query.
