from kerykeion import AstrologicalSubject, CompositeSubjectFactory


class TestCompositeSubjectFactory:
    def setup_class(self):
        self.first = AstrologicalSubject("Angelina Jolie", 1975, 6, 4, 9, 9, "Los Angeles", "US", lng=-118.15, lat=34.03, tz_str="America/Los_Angeles")
        self.second = AstrologicalSubject("Brad Pitt", 1963, 12, 18, 6, 31, "Shawnee", "US", lng=-96.56, lat=35.20, tz_str="America/Chicago")

    def test_models_give_the_same_composite_as_subjects(self):
        from_subjects = CompositeSubjectFactory(self.first, self.second).get_midpoint_composite_subject_model()
        from_models = CompositeSubjectFactory(self.first.model(), self.second.model()).get_midpoint_composite_subject_model()

        assert from_models == from_subjects
        assert from_models.first_subject == self.first.model()
