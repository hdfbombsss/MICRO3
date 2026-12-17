from flask import g, request

from .common import Service, amounts, find, page, require, scale, split, uid


class Recipe(Service):
    def __init__(self, system):
        super().__init__("recipe", system)
        self.catalog = {}
        self.aliases = {}
        for i, (name, unit, alias) in enumerate(
            [
                ("Картофель", "pcs", "картошка"),
                ("Морковь", "pcs", "морковка"),
                ("Лук", "pcs", "луковица"),
                ("Мука", "g", "мука пшеничная"),
                ("Молоко", "ml", "молоко коровье"),
            ],
            1,
        ):
            k = f"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa{i}"
            self.catalog[k] = dict(id=k, name=name, canonicalUnit=unit)
            self.aliases[k] = alias
        seed = self.doc["paths"]["/api/v1/recipes"]["get"]["responses"]["200"][
            "content"
        ]["application/json"]["example"]["items"][0]
        self.recipes = {seed["id"]: [seed]}

    def normalize(self, items):
        for item in amounts(items):
            entry = self.catalog.get(item["ingredientId"])
            require(
                entry and entry["canonicalUnit"] == item["unit"],
                422,
                "Неизвестный продукт или единица",
            )
            item["name"] = entry["name"]
        return items

    def listIngredients(self, b):
        q = request.args.get("q", "").casefold()
        return page(
            [
                x
                for k, x in self.catalog.items()
                if x["name"].casefold().startswith(q) or self.aliases[k].startswith(q)
            ]
        ), 200

    def checkIngredientBatch(self, b):
        return dict(items=self.normalize(b["items"])), 200

    def listRecipes(self, b):
        q = request.args.get("q", "").casefold()
        return page(
            sorted(
                [
                    v[-1]
                    for v in self.recipes.values()
                    if q in v[-1]["title"].casefold()
                ],
                key=lambda x: (x["title"], x["id"]),
            )
        ), 200

    def getRecipe(self, b, recipeId):
        r = find(self.recipes, recipeId)[-1]
        return r, 200, {"ETag": f'"{r["version"]}"'}

    def getRecipeVersion(self, b, recipeId, version):
        versions = find(self.recipes, recipeId)
        require(1 <= int(version) <= len(versions), 404, "Нет такой версии")
        self.logger.info("cid=%s recipe=%s version=%s", g.cid, recipeId, version)
        return versions[int(version) - 1], 200

    def publishRecipe(self, b):
        return self.save(uid(), b, 1)

    def replaceRecipe(self, b, recipeId):
        versions = find(self.recipes, recipeId)
        require(
            request.headers["If-Match"] == f'"{len(versions)}"',
            409,
            "Устаревшая версия",
        )
        return self.save(recipeId, b, len(versions) + 1)

    def save(self, k, b, v):
        self.normalize(b["ingredients"])
        r = dict(b, id=k, version=v)
        self.recipes.setdefault(k, []).append(r)
        self.emit(
            "RecipePublishedEvent",
            "recipe.published.v1",
            k,
            v,
            dict(recipeId=k, recipeVersion=v, title=b["title"]),
            g.cid,
        )
        return r, 201 if v == 1 else 200, {"ETag": f'"{v}"'}

    def matchRecipes(self, b):
        available = {
            x["ingredientId"]: x["quantity"]
            for x in self.normalize(b["availableIngredients"])
        }
        matches = []
        for versions in self.recipes.values():
            r = versions[-1]
            required = scale(r, b["portions"])
            _, missing = split(required, available)
            matches.append(
                dict(
                    recipe=r,
                    matchedIngredientCount=len(required) - len(missing),
                    missingIngredients=missing,
                )
            )
        return page(
            sorted(
                matches,
                key=lambda x: (
                    len(x["missingIngredients"]),
                    x["recipe"]["title"],
                    x["recipe"]["id"],
                ),
            )
        ), 200
