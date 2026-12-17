# Логи создания плана

Фрагменты двух локальных прогонов с брокером в памяти. Для каждого прогона отобраны строки с одним идентификатором запроса создания плана. Время и UUID при следующем запуске изменятся.

## Успешное подтверждение

```text
2026-12-17 06:04:04,674 INFO fridge.meal-plan cid=4440eff4-8e6b-4639-bb91-8802893a3034 plan=5ab771d3-391b-4b80-9dbe-5a79f092d87a state=PENDING
2026-12-17 06:04:04,675 INFO fridge.meal-plan cid=4440eff4-8e6b-4639-bb91-8802893a3034 POST /api/v1/meal-plans status=202 ms=1.1
2026-12-17 06:04:04,676 INFO fridge.gateway cid=4440eff4-8e6b-4639-bb91-8802893a3034 POST /api/v1/meal-plans status=202 ms=3.6
2026-12-17 06:04:04,677 INFO fridge.recipe cid=4440eff4-8e6b-4639-bb91-8802893a3034 recipe=11111111-1111-4111-8111-111111111111 version=1
2026-12-17 06:04:04,677 INFO fridge.recipe cid=4440eff4-8e6b-4639-bb91-8802893a3034 GET /internal/v1/recipes/<recipeId>/versions/<version> status=200 ms=0.8
2026-12-17 06:04:04,679 INFO fridge.meal-plan cid=4440eff4-8e6b-4639-bb91-8802893a3034 target=recipe method=GET attempt=1 status=200
2026-12-17 06:04:04,683 INFO fridge.pantry cid=4440eff4-8e6b-4639-bb91-8802893a3034 enqueue topic=pantry.stock.changed.v1 event=b523b48b-6be7-41ab-945a-e517725e0b72
2026-12-17 06:04:04,684 INFO fridge.pantry cid=4440eff4-8e6b-4639-bb91-8802893a3034 enqueue topic=pantry.stock.changed.v1 event=6e3fa43a-4b1b-4e4c-ba70-b000007a79bd
2026-12-17 06:04:04,684 INFO fridge.pantry cid=4440eff4-8e6b-4639-bb91-8802893a3034 plan=5ab771d3-391b-4b80-9dbe-5a79f092d87a reservation=HELD held_items=2 missing_items=1
2026-12-17 06:04:04,684 INFO fridge.pantry cid=4440eff4-8e6b-4639-bb91-8802893a3034 POST /internal/v1/pantry-reservations status=201 ms=2.5
2026-12-17 06:04:04,684 INFO fridge.shopping-list cid=4440eff4-8e6b-4639-bb91-8802893a3034 consumed topic=pantry.stock.changed.v1 event=b523b48b-6be7-41ab-945a-e517725e0b72
2026-12-17 06:04:04,685 INFO fridge.shopping-list cid=4440eff4-8e6b-4639-bb91-8802893a3034 consumed topic=pantry.stock.changed.v1 event=6e3fa43a-4b1b-4e4c-ba70-b000007a79bd
2026-12-17 06:04:04,685 INFO fridge.meal-plan cid=4440eff4-8e6b-4639-bb91-8802893a3034 target=pantry method=POST attempt=1 status=201
2026-12-17 06:04:04,685 INFO fridge.meal-plan cid=4440eff4-8e6b-4639-bb91-8802893a3034 plan=5ab771d3-391b-4b80-9dbe-5a79f092d87a state=RESERVED
2026-12-17 06:04:04,687 INFO fridge.shopping-list cid=4440eff4-8e6b-4639-bb91-8802893a3034 plan=5ab771d3-391b-4b80-9dbe-5a79f092d87a contribution=DRAFT items=1
2026-12-17 06:04:04,687 INFO fridge.shopping-list cid=4440eff4-8e6b-4639-bb91-8802893a3034 PUT /internal/v1/shopping-contributions/<planId> status=201 ms=1.0
2026-12-17 06:04:04,688 INFO fridge.meal-plan cid=4440eff4-8e6b-4639-bb91-8802893a3034 target=shopping-list method=PUT attempt=1 status=201
2026-12-17 06:04:04,689 INFO fridge.meal-plan cid=4440eff4-8e6b-4639-bb91-8802893a3034 plan=5ab771d3-391b-4b80-9dbe-5a79f092d87a state=LIST_PREPARED
2026-12-17 06:04:04,690 INFO fridge.pantry cid=4440eff4-8e6b-4639-bb91-8802893a3034 plan=5ab771d3-391b-4b80-9dbe-5a79f092d87a reservation=ALLOCATED
2026-12-17 06:04:04,690 INFO fridge.pantry cid=4440eff4-8e6b-4639-bb91-8802893a3034 POST /internal/v1/pantry-reservations/<planId>/confirmation status=200 ms=0.4
2026-12-17 06:04:04,691 INFO fridge.meal-plan cid=4440eff4-8e6b-4639-bb91-8802893a3034 target=pantry method=POST attempt=1 status=200
2026-12-17 06:04:04,691 INFO fridge.meal-plan cid=4440eff4-8e6b-4639-bb91-8802893a3034 plan=5ab771d3-391b-4b80-9dbe-5a79f092d87a state=CONFIRMED
2026-12-17 06:04:04,692 INFO fridge.meal-plan cid=4440eff4-8e6b-4639-bb91-8802893a3034 enqueue topic=meal-plan.confirmed.v1 event=6aaf6df8-2bb6-4d85-bf91-1b2d84db1511
2026-12-17 06:04:04,692 INFO fridge.shopping-list cid=4440eff4-8e6b-4639-bb91-8802893a3034 plan=5ab771d3-391b-4b80-9dbe-5a79f092d87a contribution=ACTIVE
2026-12-17 06:04:04,692 INFO fridge.shopping-list cid=4440eff4-8e6b-4639-bb91-8802893a3034 consumed topic=meal-plan.confirmed.v1 event=6aaf6df8-2bb6-4d85-bf91-1b2d84db1511
```

## Отказ покупок и компенсация

```text
2026-12-17 06:04:06,403 INFO fridge.meal-plan cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 plan=56446b64-d363-4cc0-a7af-6e4373a0ac81 state=PENDING
2026-12-17 06:04:06,404 INFO fridge.meal-plan cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 POST /api/v1/meal-plans status=202 ms=1.2
2026-12-17 06:04:06,404 INFO fridge.gateway cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 POST /api/v1/meal-plans status=202 ms=3.3
2026-12-17 06:04:06,406 INFO fridge.recipe cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 recipe=11111111-1111-4111-8111-111111111111 version=1
2026-12-17 06:04:06,407 INFO fridge.recipe cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 GET /internal/v1/recipes/<recipeId>/versions/<version> status=200 ms=0.8
2026-12-17 06:04:06,409 INFO fridge.meal-plan cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 target=recipe method=GET attempt=1 status=200
2026-12-17 06:04:06,413 INFO fridge.pantry cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 enqueue topic=pantry.stock.changed.v1 event=d5309b55-59c1-4215-9d21-fa174ee03f2c
2026-12-17 06:04:06,414 INFO fridge.pantry cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 enqueue topic=pantry.stock.changed.v1 event=0069ef85-7845-4115-9300-5ad1c45edbc2
2026-12-17 06:04:06,414 INFO fridge.pantry cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 plan=56446b64-d363-4cc0-a7af-6e4373a0ac81 reservation=HELD held_items=2 missing_items=1
2026-12-17 06:04:06,414 INFO fridge.pantry cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 POST /internal/v1/pantry-reservations status=201 ms=2.0
2026-12-17 06:04:06,414 INFO fridge.shopping-list cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 consumed topic=pantry.stock.changed.v1 event=d5309b55-59c1-4215-9d21-fa174ee03f2c
2026-12-17 06:04:06,416 INFO fridge.shopping-list cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 consumed topic=pantry.stock.changed.v1 event=0069ef85-7845-4115-9300-5ad1c45edbc2
2026-12-17 06:04:06,416 INFO fridge.meal-plan cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 target=pantry method=POST attempt=1 status=201
2026-12-17 06:04:06,416 INFO fridge.meal-plan cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 plan=56446b64-d363-4cc0-a7af-6e4373a0ac81 state=RESERVED
2026-12-17 06:04:06,420 ERROR fridge.shopping-list cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 PUT /internal/v1/shopping-contributions/<planId> status=503 ms=2.0
2026-12-17 06:04:06,421 WARNING fridge.meal-plan cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 target=shopping-list method=PUT attempt=1 status=503
2026-12-17 06:04:06,475 ERROR fridge.shopping-list cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 PUT /internal/v1/shopping-contributions/<planId> status=503 ms=0.5
2026-12-17 06:04:06,476 WARNING fridge.meal-plan cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 target=shopping-list method=PUT attempt=2 status=503
2026-12-17 06:04:06,580 ERROR fridge.shopping-list cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 PUT /internal/v1/shopping-contributions/<planId> status=503 ms=0.7
2026-12-17 06:04:06,581 WARNING fridge.meal-plan cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 target=shopping-list method=PUT attempt=3 status=503
2026-12-17 06:04:06,733 WARNING fridge.shopping-list cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 GET /internal/v1/shopping-contributions/<planId> status=404 ms=0.3
2026-12-17 06:04:06,734 WARNING fridge.meal-plan cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 target=shopping-list method=GET attempt=1 status=404
2026-12-17 06:04:06,734 INFO fridge.meal-plan cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 plan=56446b64-d363-4cc0-a7af-6e4373a0ac81 state=COMPENSATING
2026-12-17 06:04:06,736 INFO fridge.shopping-list cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 DELETE /internal/v1/shopping-contributions/<planId> status=204 ms=0.4
2026-12-17 06:04:06,736 INFO fridge.meal-plan cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 target=shopping-list method=DELETE attempt=1 status=204
2026-12-17 06:04:06,739 INFO fridge.pantry cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 enqueue topic=pantry.stock.changed.v1 event=7d857201-3de2-4ba3-9018-d93c395fcd70
2026-12-17 06:04:06,739 INFO fridge.pantry cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 enqueue topic=pantry.stock.changed.v1 event=870c4c58-f0e0-4163-9634-70d141e62e60
2026-12-17 06:04:06,739 INFO fridge.pantry cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 plan=56446b64-d363-4cc0-a7af-6e4373a0ac81 reservation=RELEASED
2026-12-17 06:04:06,739 INFO fridge.pantry cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 DELETE /internal/v1/pantry-reservations/<planId> status=204 ms=1.7
2026-12-17 06:04:06,739 INFO fridge.shopping-list cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 consumed topic=pantry.stock.changed.v1 event=7d857201-3de2-4ba3-9018-d93c395fcd70
2026-12-17 06:04:06,740 INFO fridge.shopping-list cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 consumed topic=pantry.stock.changed.v1 event=870c4c58-f0e0-4163-9634-70d141e62e60
2026-12-17 06:04:06,740 INFO fridge.meal-plan cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 target=pantry method=DELETE attempt=1 status=204
2026-12-17 06:04:06,740 INFO fridge.meal-plan cid=1272bfc2-be7f-4ebc-9a97-ac0a1c419c59 plan=56446b64-d363-4cc0-a7af-6e4373a0ac81 state=FAILED
```
