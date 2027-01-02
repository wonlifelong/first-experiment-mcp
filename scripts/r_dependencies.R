# Restore and check the direct R analysis dependencies from the repository root.
refs <- readLines("r-packages.txt", warn=FALSE)
parts <- strsplit(refs, "@", fixed=TRUE)
names <- vapply(parts, `[`, "", 1)
versions <- vapply(parts, `[`, "", 2)
if ("--install" %in% commandArgs(trailingOnly=TRUE)) {
    if (!requireNamespace("pak", quietly=TRUE)) {
        install.packages("pak", repos="https://cloud.r-project.org")
    }
    pak::pkg_install(refs, dependencies=NA, upgrade=FALSE)
}
stopifnot(getRversion() == package_version("4.6.0"), capabilities("cairo"))
for (i in seq_along(names)) {
    actual <- packageVersion(names[i])
    if (actual != package_version(versions[i])) {
        stop(names[i], ": expected ", versions[i], ", got ", actual)
    }
    loadNamespace(names[i])
}
sessionInfo()
